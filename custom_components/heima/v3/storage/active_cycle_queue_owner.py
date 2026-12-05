"""One active cycle's loss-free or overflow-bearing durable queue batch."""

from collections.abc import Callable

from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..runtime.event_buffer import EventOccurrenceBuffer
from ..runtime.event_claim_admission import EventClaimAdmission
from ..runtime.event_cycle_ingress import EventCycleIngress
from ..runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from ..runtime.history_view_requirement_staging import EventBufferStream
from ..runtime.in_process_continuity import InProcessContinuity
from ..runtime.pending_facts import PreparedPendingFact, prepare_pending_fact
from ..runtime.queue_loss import GlobalQueueLoss, LossStreamBinding
from ..runtime.retry_queue_policy import queued_fact_bytes
from ..runtime.state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from .cycle_append_accounting import CycleAppendAccounting
from .overflow_cycle_owner import OverflowCycleOwner
from .sqlite_baseline_validity import BaselineSeedWrite
from .sqlite_cycle_batch import CycleFactBatchWrite
from .sqlite_queue_attempt_batch import QueueAttemptBatchWrite
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)


class ActiveCycleQueueOwner(OverflowCycleOwner):
    """Use the same bounded queue for ordinary and loss-bearing active cycles."""

    def __init__(
        self,
        queue: FactRetryQueue,
        inventory: AccountingInventory,
        host: SQLiteWriterHost,
        bindings: tuple[LossStreamBinding, ...],
        *,
        run_id: str,
        cycle_id: int,
        epoch_id: str,
        baseline_epoch_id: str | None = None,
        baseline_loss: GlobalQueueLoss | None = None,
        pending_baseline_keys: frozenset[FactIdentityKey] = frozenset(),
        prior_owner: Callable[[int], "ActiveCycleQueueOwner | None"] | None = None,
    ) -> None:
        super().__init__(
            queue,
            inventory,
            host,
            bindings,
            run_id=run_id,
            epoch_id=epoch_id,
            baseline_epoch_id=baseline_epoch_id,
            baseline_loss=baseline_loss,
        )
        self._start_cycle_id = cycle_id
        self._pending_baseline_keys = pending_baseline_keys
        self._prior_owner = prior_owner

    def _apply_discarded(
        self, discarded: tuple[AppendOrder, ...], *, register_global_loss: bool = True
    ) -> None:
        previous: dict[int, list[AppendOrder]] = {}
        current: list[AppendOrder] = []
        for order in discarded:
            if order.cycle_id == self._start_cycle_id:
                current.append(order)
            else:
                previous.setdefault(order.cycle_id, []).append(order)
        for cycle_id, orders in previous.items():
            owner = self._prior_owner(cycle_id) if self._prior_owner is not None else None
            if owner is None:
                raise RuntimeError("Queue discarded an unowned append position")
            OverflowCycleOwner._apply_discarded(owner, tuple(orders), register_global_loss=False)
        super()._apply_discarded(tuple(current), register_global_loss=register_global_loss)

    @property
    def seeded_keys(self) -> frozenset[FactIdentityKey]:
        """Keys whose exact seed fact and validity metadata committed together."""
        return frozenset(self._seeds) if self._committed else frozenset()

    @property
    def cycle_id(self) -> int:
        return self._start_cycle_id

    @property
    def pending_seed_keys(self) -> frozenset[FactIdentityKey]:
        return frozenset(self._seeds)

    def can_admit_baseline(self, fact: HouseFact, order: AppendOrder) -> bool:
        """Reserve exact fact and future marker bytes without queue eviction."""
        marker_bytes = len(
            CycleCommitMarker(order.cycle_id, fact.when).projection().canonical_bytes
        )
        return (
            self._queue.accounted_bytes + len(queued_fact_bytes(fact, order)) + marker_bytes
            <= self._queue.capacity_bytes
        )

    @property
    def marker_retained(self) -> bool:
        """Whether this completed cycle has a durable marker after settlement."""
        return self._committed and self._marker_retained

    def admit_state(self, transition: AcceptedStateTransition) -> None:
        AcceptedStateTransition.__post_init__(transition)
        if transition.order.cycle_id != self._start_cycle_id:
            raise ValueError("State admission differs from the active cycle")
        prepared = prepare_pending_fact(transition.fact, transition.order, "state")
        self.admit_prepared(prepared)
        key = fact_identity_key(transition.fact)
        loss = self._baseline_loss
        epoch_id = self._baseline_epoch_id
        if (
            loss is not None
            and epoch_id is not None
            and key in self._pending_baseline_keys
            and transition.order in self._facts
            and (self._queue.global_loss is None or self._queue.global_loss is loss)
        ):
            self.register_seed(BaselineSeedWrite(epoch_id, loss, self._run_id, prepared))

    def admit_prepared_event(self, prepared: PreparedPendingFact) -> None:
        if prepared.candidate.kind != "event":
            raise ValueError("Active event admission requires event semantics")
        if prepared.candidate.order.cycle_id != self._start_cycle_id:
            raise ValueError("Event admission differs from the active cycle")
        self.admit_prepared(prepared)

    def bind_event_ingress(
        self,
        *,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        claims: EventClaimAdmission,
        buffer: EventOccurrenceBuffer,
        continuity: InProcessContinuity,
        producer_id: str,
    ) -> EventCycleIngress:
        if cycle.cycle_id != self._start_cycle_id:
            raise ValueError("Event ingress and active queue owner must share one cycle")

        def mark_failed_stream(stream: EventBufferStream) -> None:
            try:
                continuity.invalidate_metadata(stream=stream)
            except ValueError:
                continuity.invalidate_metadata()

        return EventCycleIngress(
            cycle=cycle,
            coordinator=coordinator,
            claims=claims,
            buffer=buffer,
            producer_id=producer_id,
            deliver=self.admit_prepared_event,
            on_forwarding_failure=mark_failed_stream,
        )

    def seal(self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant) -> None:
        if completed.input_barrier.cycle_id != self._start_cycle_id:
            raise ValueError("Completed boundary differs from the active cycle")
        if self._appends is None:
            self._appends = CycleAppendAccounting(self._inventory, completed.input_barrier.cycle_id)
        super().seal(completed, completed_at=completed_at)

    @staticmethod
    def dispatch_backlog(
        owners: tuple["ActiveCycleQueueOwner", ...], *, retry_failed: bool = False
    ) -> tuple[WriterAttempt[AccountedSQLResult], FactQueueAttempt]:
        """Write all sealed cycles from one queue lease and one accounted transaction."""
        if not owners:
            raise ValueError("Backlog requires a sealed cycle")
        first = owners[0]
        if any(
            owner._blocked or owner._marker is None or owner._committed or owner._active is not None
            for owner in owners
        ):
            raise RuntimeError("Backlog contains an unavailable cycle")
        if any(
            owner._queue is not first._queue or owner._inventory is not first._inventory
            for owner in owners
        ):
            raise RuntimeError("Backlog owners differ in queue or inventory")
        owned = frozenset(
            item
            for owner in owners
            for item in (
                *(record.item for record in owner._facts.values()),
                *owner._loss_items.values(),
                owner._marker_item,
            )
            if item is not None
        )
        if owned != first._inventory.pending_items_since(first._start_sequence):
            raise RuntimeError("Backlog has an independent pending obligation")
        end_marker = owners[-1]._prepared_marker
        assert end_marker is not None
        queue_attempt = first._queue.lease_through(end_marker.candidate.order)
        try:
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            expected = tuple(
                record.prepared for owner in owners for record in owner._facts.values()
            )
            if len(leased) != len(expected) or any(
                actual is not original for actual, original in zip(leased, expected, strict=True)
            ):
                raise RuntimeError("Backlog lease differs from accepted facts")
            boundaries = tuple(owner._prepared_marker for owner in owners if owner._marker_retained)
            if queue_attempt.boundaries != boundaries:
                raise RuntimeError("Backlog lease differs from completed boundaries")
            for owner in owners:
                owner._require_loss_coverage(queue_attempt)
                if not owner._marker_retained and owner._facts:
                    raise RuntimeError("Discarded boundary cannot certify retained facts")
            batches = tuple(
                CycleFactBatchWrite(
                    owner._run_id,
                    owner._marker,
                    tuple(
                        record.prepared
                        for record in owner._facts.values()
                        if record.prepared is not None
                    ),
                )
                for owner in owners
                if owner._marker_retained and owner._marker is not None
            )
            seeds = tuple(seed for owner in owners for seed in owner._seeds.values())
            write = QueueAttemptBatchWrite(
                queue_attempt,
                first._bindings,
                batches,
                epoch_id=first._epoch_id if queue_attempt.global_loss is not None else None,
                seeds=seeds,
            )
            resolutions = (
                tuple(
                    AccountingResolution(record.item, "written")
                    for owner in owners
                    for record in owner._facts.values()
                )
                + tuple(
                    AccountingResolution(item, "written")
                    for owner in owners
                    for item in owner._loss_items.values()
                )
                + tuple(
                    AccountingResolution(
                        owner._marker_item,
                        "written" if owner._marker_retained else "loss_declared",
                    )
                    for owner in owners
                    if owner._marker_item is not None
                )
            )
            forgotten = max((owner._forgotten_through or 0 for owner in owners), default=0) or None

            def operation(connection):
                changed = write(connection)
                return TransactionResult(
                    AccountedSQLResult(resolutions, forgotten_through=forgotten),
                    changed,
                )

            attempt = first._inventory.dispatch(
                first._host,
                "facts",
                resolutions,
                operation,
                retry_failed=retry_failed,
                forgotten_through=forgotten,
            )
        except Exception:
            first._queue.retry(queue_attempt)
            raise
        return attempt, queue_attempt

    @staticmethod
    def settle_backlog(
        owners: tuple["ActiveCycleQueueOwner", ...],
        attempt: WriterAttempt[AccountedSQLResult],
        queue_attempt: FactQueueAttempt,
        completion: WriterCompletion[AccountedSQLResult],
    ) -> None:
        first = owners[0]
        first._inventory.settle(
            first._host, attempt, completion, retained=completion.error is not None
        )
        if completion.error is None:
            first._queue.acknowledge(queue_attempt)
            for owner in owners:
                owner._committed = True
        else:
            first._queue.retry(queue_attempt)

    def dispatch(self, *, retry_failed: bool = False) -> WriterAttempt[AccountedSQLResult]:
        if self._loss_items:
            return super().dispatch(retry_failed=retry_failed)
        if self._blocked or self._marker is None or self._committed or self._active is not None:
            raise RuntimeError("Active cycle cannot dispatch")
        self._require_owned_inventory()
        assert self._prepared_marker is not None
        queue_attempt = self._queue.lease_through(self._prepared_marker.candidate.order)
        try:
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            expected = tuple(record.prepared for record in self._facts.values())
            if len(leased) != len(expected) or any(
                actual is not original for actual, original in zip(leased, expected, strict=True)
            ):
                raise RuntimeError("Active queue lease differs from accepted facts")
            if queue_attempt.boundaries != (self._prepared_marker,):
                raise RuntimeError("Active queue lease differs from completed boundary")
            if queue_attempt.stream_losses or queue_attempt.global_loss is not None:
                raise RuntimeError("Active loss-free branch cannot omit a loss marker")
            batch = CycleFactBatchWrite(self._run_id, self._marker, leased)
            resolutions = tuple(
                AccountingResolution(record.item, "written") for record in self._facts.values()
            )
            assert self._marker_item is not None
            resolutions += (AccountingResolution(self._marker_item, "written"),)

            def operation(connection):
                write = QueueAttemptBatchWrite(
                    queue_attempt,
                    self._bindings,
                    (batch,),
                    seeds=tuple(self._seeds.values()),
                )
                changed = write(connection)
                return TransactionResult(AccountedSQLResult(resolutions), changed)

            attempt = self._inventory.dispatch(
                self._host, "facts", resolutions, operation, retry_failed=retry_failed
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._active = (attempt, queue_attempt)
        return attempt
