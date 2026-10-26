"""One loss-free cycle write; no intake or coverage authority."""

from ..contracts.instants import EvidenceInstant
from ..runtime.event_buffer import EventOccurrenceBuffer
from ..runtime.event_claim_admission import EventClaimAdmission
from ..runtime.event_cycle_ingress import EventCycleIngress
from ..runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from ..runtime.history_view_requirement_staging import EventBufferStream
from ..runtime.in_process_continuity import InProcessContinuity
from ..runtime.pending_cycle_marker import PreparedPendingCycleMarker, prepare_pending_cycle_marker
from ..runtime.pending_facts import PreparedPendingFact, prepare_pending_fact
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.state_acceptance import (
    AcceptedStateTransition,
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
from .sqlite_cycle_batch import CycleFactBatchWrite, compose_loss_free_cycle
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class LossFreeCycleOwner:
    """Bind accepted state/event appends to their exact queue and SQLite attempt.

    This narrow owner cannot handle overflow or independent audit.
    A refusal leaves the process gap open and issues no coverage,
    producer-completeness, orderly-stop or watermark proof. The caller retains
    the coordinator's active-generation and buffer-forwarding duties.
    """

    def __init__(
        self,
        queue: FactRetryQueue,
        inventory: AccountingInventory,
        host: SQLiteWriterHost,
        *,
        run_id: str,
        cycle_id: int,
    ) -> None:
        if type(queue) is not FactRetryQueue or type(inventory) is not AccountingInventory:
            raise TypeError("Cycle owner requires its concrete queue and accounting inventory")
        if type(host) is not SQLiteWriterHost:
            raise TypeError("Cycle owner requires its serialized writer host")
        if type(run_id) is not str or not run_id:
            raise ValueError("Cycle owner requires a nonempty run id")
        self._queue = queue
        self._inventory = inventory
        self._host = host
        self._run_id = run_id
        self._cycle_id = cycle_id
        self._appends = CycleAppendAccounting(inventory, cycle_id)
        self._starting_sequence = inventory.through_sequence
        self._items: list[PreparedPendingFact] = []
        self._resolutions: list[AccountingResolution] = []
        self._operation: CycleFactBatchWrite | None = None
        self._boundary: PreparedPendingCycleMarker | None = None
        self._active: tuple[WriterAttempt[AccountedSQLResult], FactQueueAttempt] | None = None
        self._blocked = False
        self._committed = False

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
        """Bind an exact event port to this cycle's loss-free queue owner.

        The trusted producer still proves source and edge identity. A failed
        append blocks the ingress and this owner; the coordinator must record
        the continuity gap before claiming complete observation.
        """
        if type(cycle) is not StateCycleContext or cycle.cycle_id != self._cycle_id:
            raise ValueError("Event ingress and loss-free owner must share one cycle")
        if self._blocked or self._operation is not None or self._committed:
            raise RuntimeError("Cycle admission is blocked or closed")
        if type(continuity) is not InProcessContinuity:
            raise TypeError("Event delivery needs an in-process continuity owner")

        def mark_failed_stream(stream: EventBufferStream) -> None:
            try:
                continuity.invalidate_metadata(stream=stream)
            except ValueError:
                # A claimed event absent from the continuity inventory must
                # invalidate process-wide completeness instead.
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

    def _require_only_owned_obligations(self) -> None:
        """A fact-only transaction must not leave a same-cycle item behind."""
        if self._inventory.through_sequence != self._starting_sequence + len(self._resolutions):
            raise RuntimeError("Loss-free cycle has an independent obligation")

    def admit_state(self, transition: AcceptedStateTransition) -> None:
        """Register before queue handoff on the coordinator thread, without await."""
        if self._blocked or self._operation is not None or self._committed:
            raise RuntimeError("Cycle admission is blocked or closed")
        try:
            if type(transition) is not AcceptedStateTransition:
                raise TypeError("Cycle owner needs an accepted state transition")
            AcceptedStateTransition.__post_init__(transition)
            prepared = prepare_pending_fact(transition.fact, transition.order, "state")
            self._admit_prepared(prepared)
        except Exception:
            self._blocked = True
            raise

    def admit_prepared_event(self, prepared: PreparedPendingFact) -> None:
        """Forward a producer-authorized event; this owner grants no source authority.

        The producer must already have checked its active claim, source, event
        family deduplication and short-term buffer delivery. This method only
        preserves one prepared event's original order and durable identity.
        """
        if self._blocked or self._operation is not None or self._committed:
            raise RuntimeError("Cycle admission is blocked or closed")
        try:
            if type(prepared) is not PreparedPendingFact:
                raise TypeError("Cycle event admission requires a prepared fact")
            if prepared.candidate.kind != "event":
                raise ValueError("Cycle event admission requires event semantics")
            self._admit_prepared(prepared)
        except Exception:
            self._blocked = True
            raise

    def _admit_prepared(self, prepared: PreparedPendingFact) -> None:
        obligation = self._appends.register_append(prepared.candidate.order, "fact")
        self._items.append(prepared)
        self._resolutions.append(AccountingResolution(obligation, "written"))
        admission = self._queue.admit(prepared)
        if admission.discarded:
            raise RuntimeError("Loss-free cycle cannot admit an overflowed fact")

    def seal(self, completed: CompletedCycleBoundary, *, completed_at: EvidenceInstant) -> None:
        """Require the complete queue prefix and account the cycle marker."""
        if self._blocked or self._operation is not None or self._committed:
            raise RuntimeError("Cycle is blocked or already sealed")
        self._require_only_owned_obligations()
        if self._queue.stream_losses or self._queue.global_loss is not None:
            raise RuntimeError("Loss-free cycle cannot omit queued loss markers")
        if self._queue.pending_orders != tuple(item.candidate.order for item in self._items):
            raise RuntimeError("Fact queue differs from this cycle's accepted append inventory")
        operation = compose_loss_free_cycle(
            self._run_id, completed, tuple(self._items), completed_at=completed_at
        )
        marker_item = self._inventory.register("continuity")
        self._resolutions.append(AccountingResolution(marker_item, "written"))
        self._appends.seal(completed)
        boundary = prepare_pending_cycle_marker(completed, operation.marker)
        admission = self._queue.admit_boundary(boundary)
        if not admission.retained or admission.discarded:
            self._blocked = True
            raise RuntimeError("Loss-free cycle cannot admit an overflowed boundary")
        self._boundary = boundary
        self._operation = operation

    def dispatch(self, *, retry_failed: bool = False) -> WriterAttempt[AccountedSQLResult]:
        """Lease original refs; SQL checks exact accounting membership before COMMIT."""
        if self._operation is None or self._committed or self._active is not None:
            raise RuntimeError("Cycle is unsealed, committed or already dispatched")
        self._require_only_owned_obligations()
        assert self._boundary is not None
        queue_attempt = self._queue.lease_through(self._boundary.candidate.order)
        if queue_attempt.stream_losses or queue_attempt.global_loss is not None:
            self._queue.retry(queue_attempt)
            raise RuntimeError("Loss-free cycle cannot omit a newly queued loss marker")
        lease = queue_attempt.lease
        leased = () if lease is None else lease.items
        if (
            queue_attempt.boundaries != (self._boundary,)
            or len(leased) != len(self._items)
            or any(actual is not expected for actual, expected in zip(leased, self._items))
        ):
            self._queue.retry(queue_attempt)
            raise RuntimeError("Cycle queue lease differs from original accepted facts or boundary")
        operation = self._operation
        resolutions = tuple(self._resolutions)

        def write(connection):
            result = operation(connection)
            return TransactionResult(AccountedSQLResult(resolutions), result.inserted)

        try:
            attempt = self._inventory.dispatch(
                self._host, "facts", resolutions, write, retry_failed=retry_failed
            )
        except Exception:
            self._queue.retry(queue_attempt)
            raise
        self._active = (attempt, queue_attempt)
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
    ) -> DurableWriteOutcome | None:
        """Acknowledge original refs only after their matched durable completion."""
        if self._active is None or self._active[0] is not attempt:
            raise RuntimeError("Cycle writer attempt is not current")
        outcome = self._inventory.settle(
            self._host, attempt, completion, retained=completion.error is not None
        )
        queue_attempt = self._active[1]
        self._active = None
        if completion.error is None:
            self._queue.acknowledge(queue_attempt)
            self._committed = True
        else:
            self._queue.retry(queue_attempt)
        return outcome
