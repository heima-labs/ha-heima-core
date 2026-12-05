"""One active cycle's loss-free or overflow-bearing durable queue batch."""

from collections.abc import Callable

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
from .accounting_inventory import AccountingInventory
from .cycle_append_accounting import CycleAppendAccounting
from .overflow_cycle_owner import OverflowCycleOwner
from .sqlite_baseline_validity import BaselineSeedWrite
from .writer_host import SQLiteWriterHost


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
