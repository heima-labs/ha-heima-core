"""One active cycle's loss-free or overflow-bearing durable queue batch."""

from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..runtime.event_buffer import EventOccurrenceBuffer
from ..runtime.event_claim_admission import EventClaimAdmission
from ..runtime.event_cycle_ingress import EventCycleIngress
from ..runtime.fact_retry_queue import FactRetryQueue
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
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt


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

    @property
    def seeded_keys(self) -> frozenset[FactIdentityKey]:
        """Keys whose exact seed fact and validity metadata committed together."""
        return frozenset(self._seeds) if self._committed else frozenset()

    @property
    def pending_seed_keys(self) -> frozenset[FactIdentityKey]:
        return frozenset(self._seeds)

    def can_admit_baseline(self, fact: HouseFact, order: AppendOrder) -> bool:
        """Reserve exact fact and future marker bytes without queue eviction."""
        marker_bytes = len(
            CycleCommitMarker(order.cycle_id, fact.when).projection().canonical_bytes
        )
        return (
            self._queue.accounted_bytes
            + len(queued_fact_bytes(fact, order))
            + marker_bytes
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
            raise ValueError(
                "Event ingress and active queue owner must share one cycle"
            )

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

    def seal(
        self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant
    ) -> None:
        if completed.input_barrier.cycle_id != self._start_cycle_id:
            raise ValueError("Completed boundary differs from the active cycle")
        if self._appends is None:
            self._appends = CycleAppendAccounting(
                self._inventory, completed.input_barrier.cycle_id
            )
        super().seal(completed, completed_at=completed_at)

    def dispatch(
        self, *, retry_failed: bool = False
    ) -> WriterAttempt[AccountedSQLResult]:
        if self._loss_items:
            return super().dispatch(retry_failed=retry_failed)
        if (
            self._blocked
            or self._marker is None
            or self._committed
            or self._active is not None
        ):
            raise RuntimeError("Active cycle cannot dispatch")
        self._require_owned_inventory()
        assert self._prepared_marker is not None
        queue_attempt = self._queue.lease_through(self._prepared_marker.candidate.order)
        try:
            leased = () if queue_attempt.lease is None else queue_attempt.lease.items
            expected = tuple(record.prepared for record in self._facts.values())
            if len(leased) != len(expected) or any(
                actual is not original
                for actual, original in zip(leased, expected, strict=True)
            ):
                raise RuntimeError("Active queue lease differs from accepted facts")
            if queue_attempt.boundaries != (self._prepared_marker,):
                raise RuntimeError("Active queue lease differs from completed boundary")
            if queue_attempt.stream_losses or queue_attempt.global_loss is not None:
                raise RuntimeError("Active loss-free branch cannot omit a loss marker")
            batch = CycleFactBatchWrite(self._run_id, self._marker, leased)
            resolutions = tuple(
                AccountingResolution(record.item, "written")
                for record in self._facts.values()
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
