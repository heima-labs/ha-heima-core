"""One active cycle's loss-free or overflow-bearing durable queue batch."""

from ..contracts.instants import EvidenceInstant
from ..runtime.event_buffer import EventOccurrenceBuffer
from ..runtime.event_claim_admission import EventClaimAdmission
from ..runtime.event_cycle_ingress import EventCycleIngress
from ..runtime.fact_retry_queue import FactRetryQueue
from ..runtime.history_view_requirement_staging import EventBufferStream
from ..runtime.in_process_continuity import InProcessContinuity
from ..runtime.pending_facts import PreparedPendingFact, prepare_pending_fact
from ..runtime.queue_loss import LossStreamBinding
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
from .overflow_cycle_owner import OverflowCycleOwner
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
    ) -> None:
        super().__init__(
            queue, inventory, host, bindings, run_id=run_id, epoch_id=epoch_id
        )
        self._start_cycle_id = cycle_id

    @property
    def marker_retained(self) -> bool:
        """Whether this completed cycle has a durable marker after settlement."""
        return self._committed and self._marker_retained

    def admit_state(self, transition: AcceptedStateTransition) -> None:
        AcceptedStateTransition.__post_init__(transition)
        if transition.order.cycle_id != self._start_cycle_id:
            raise ValueError("State admission differs from the active cycle")
        self.admit_prepared(
            prepare_pending_fact(transition.fact, transition.order, "state")
        )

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
                write = QueueAttemptBatchWrite(queue_attempt, self._bindings, (batch,))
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
