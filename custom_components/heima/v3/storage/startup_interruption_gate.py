"""Startup read gate backed by a matched durable interruption opening."""

from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.intake_evidence import CompleteIntakeEvidence
from ..runtime.persistence_health import DurableWriteOutcome
from .accounting_inventory import AccountingInventory
from .continuity_accounting import ContinuityAccountingBarrier
from .process_interruption_history import ReadProcessInterruptionCoverage
from .sqlite_process_interruption import (
    CloseProcessInterruption,
    OpenStartupInterruption,
    OrderlyObservationStopResult,
    ProcessInterruptionClosure,
    ProcessInterruptionOpening,
    RecordOrderlyObservationStop,
    compose_orderly_observation_stop,
)
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)


class StartupInterruptionGate:
    """Keep historical completeness unavailable until startup opening COMMIT.

    The historical read adapter must call require_durable_opening before using
    any continuity evidence. A null start remains unknown even after COMMIT.
    """

    def __init__(self) -> None:
        self._active: (
            tuple[SQLiteWriterHost, WriterAttempt[ProcessInterruptionOpening]] | None
        ) = None
        self._opening: ProcessInterruptionOpening | None = None
        self._closing: (
            tuple[
                SQLiteWriterHost,
                WriterAttempt[ProcessInterruptionClosure],
                CloseProcessInterruption,
            ]
            | None
        ) = None
        self._closure: ProcessInterruptionClosure | None = None
        self._drain_inventory: AccountingInventory | None = None
        self._drain_run_id: str | None = None
        self._stop_operation: RecordOrderlyObservationStop | None = None
        self._stopping: (
            tuple[SQLiteWriterHost, WriterAttempt[OrderlyObservationStopResult]] | None
        ) = None
        self._stop: OrderlyObservationStopResult | None = None

    @property
    def ready(self) -> bool:
        return self._opening is not None

    def require_durable_opening(self) -> ProcessInterruptionOpening:
        if self._opening is None:
            raise RuntimeError("Startup interruption opening is not durable")
        return self._opening

    def require_durable_closure(self) -> ProcessInterruptionClosure:
        if self._closure is None:
            raise RuntimeError("Process interruption closure is not durable")
        return self._closure

    def require_durable_stop(self) -> OrderlyObservationStopResult:
        if self._stop is None:
            raise RuntimeError("Orderly observation stop is not durable")
        return self._stop

    def begin_orderly_drain(
        self, inventory: AccountingInventory, run_id: str, observed_at: EvidenceInstant
    ) -> ContinuityAccountingBarrier:
        if self._closure is None:
            raise RuntimeError("Orderly drain requires durable interruption closure")
        if self._drain_inventory is not None:
            raise RuntimeError("Orderly drain is already in progress")
        if type(inventory) is not AccountingInventory:
            raise TypeError("Orderly drain requires its accounting inventory")
        if type(run_id) is not str or not run_id:
            raise ValueError("Orderly drain requires a nonempty run ID")
        freeze_persisted_projection({"run_id": run_id})
        parse_instant(observed_at)
        if observed_at < self._closure.closed_at:
            raise ValueError("Orderly drain cannot start before durable closure")
        barrier = inventory.freeze_orderly_drain(observed_at)
        self._drain_inventory = inventory
        self._drain_run_id = run_id
        return barrier

    def dispatch_stop(
        self,
        host: SQLiteWriterHost,
        *,
        inventory_complete: bool,
        producer_blocked_at: EvidenceInstant | None,
        retry_failed: bool = False,
    ) -> WriterAttempt[OrderlyObservationStopResult]:
        if self._drain_inventory is None or self._drain_run_id is None:
            raise RuntimeError("Orderly drain has not begun")
        if self._stop is not None or self._stopping is not None:
            raise RuntimeError("Orderly stop is ready or already dispatched")
        proof = self._drain_inventory.require_written_drain(
            inventory_complete=inventory_complete,
            producer_blocked_at=producer_blocked_at,
        )
        if self._stop_operation is None:
            self._stop_operation = compose_orderly_observation_stop(
                self._drain_run_id, proof
            )
        elif self._stop_operation.proof.barrier is not proof.barrier:
            raise RuntimeError("Orderly stop retry has a different final barrier")
        operation = self._stop_operation

        def write(connection):
            result = operation(connection)
            return TransactionResult(result, result.recorded)

        attempt = host.dispatch(
            "process_interruption", write, write_pending=True, retry_failed=retry_failed
        )
        self._stopping = (host, attempt)
        return attempt

    def settle_stop(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[OrderlyObservationStopResult],
        completion: WriterCompletion[OrderlyObservationStopResult],
    ) -> DurableWriteOutcome | None:
        if (
            self._stopping is None
            or self._stopping[0] is not host
            or self._stopping[1] is not attempt
        ):
            raise RuntimeError("Orderly stop attempt is not current")
        outcome = host.settle(
            attempt, completion, retained=completion.error is not None
        )
        self._stopping = None
        if completion.error is None:
            if type(completion.value) is not OrderlyObservationStopResult:
                raise RuntimeError("Orderly stop lost its SQL result")
            if (
                self._stop_operation is None
                or completion.value.stopped_at
                != self._stop_operation.proof.barrier.observed_at
            ):
                raise RuntimeError("Orderly stop result does not match the drain")
            self._stop = completion.value
        return outcome

    def assess_process_coverage(
        self, request: HistoryInterval, *, metadata_trustworthy: bool
    ) -> ObservationCoverage:
        """Project this gap; the caller still proves other metadata exhaustive."""
        if self._drain_inventory is not None:
            raise RuntimeError("Historical reads are closed during orderly drain")
        opening = self.require_durable_opening()
        if type(metadata_trustworthy) is not bool:
            raise TypeError("Continuity metadata trust must be boolean")
        closure = self._closure
        if opening.start_at is None:
            unknown_affects_request = (
                closure is None or request.start < closure.closed_at
            )
            return assess_observation_coverage(
                request,
                (),
                metadata_trustworthy=metadata_trustworthy
                and not unknown_affects_request,
            )
        gaps: tuple[ObservationGap, ...]
        if closure is not None:
            gaps = (
                ObservationGap(
                    HistoryInterval(opening.start_at, closure.closed_at, True, False),
                    "process_interruption",
                ),
            )
        elif request.end >= opening.start_at:
            gaps = (
                ObservationGap(
                    HistoryInterval(opening.start_at, request.end, True, True),
                    "process_interruption",
                ),
            )
        else:
            gaps = ()
        return assess_observation_coverage(
            request, gaps, metadata_trustworthy=metadata_trustworthy
        )

    def history_read(
        self, request: HistoryInterval, *, metadata_trustworthy: bool
    ) -> ReadProcessInterruptionCoverage:
        """Prepare a bounded SQL read of current and earlier process gaps."""
        opening = self.require_durable_opening()
        current = self.assess_process_coverage(
            request, metadata_trustworthy=metadata_trustworthy
        )
        return ReadProcessInterruptionCoverage(
            request, opening, self._closure, current, metadata_trustworthy
        )

    def dispatch_close(
        self,
        host: SQLiteWriterHost,
        intake: CompleteIntakeEvidence,
        *,
        retry_failed: bool = False,
    ) -> WriterAttempt[ProcessInterruptionClosure]:
        if self._opening is None:
            raise RuntimeError("Process interruption opening is not durable")
        if self._closure is not None or self._closing is not None:
            raise RuntimeError(
                "Process interruption closure is ready or already dispatched"
            )
        operation = CloseProcessInterruption(self._opening, intake)

        def write(connection):
            result = operation(connection)
            return TransactionResult(result, result.closed)

        attempt = host.dispatch(
            "process_interruption", write, write_pending=True, retry_failed=retry_failed
        )
        self._closing = (host, attempt, operation)
        return attempt

    def settle_close(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[ProcessInterruptionClosure],
        completion: WriterCompletion[ProcessInterruptionClosure],
    ) -> DurableWriteOutcome | None:
        if (
            self._closing is None
            or self._closing[0] is not host
            or self._closing[1] is not attempt
        ):
            raise RuntimeError("Process interruption closure attempt is not current")
        operation = self._closing[2]
        outcome = host.settle(
            attempt, completion, retained=completion.error is not None
        )
        self._closing = None
        if completion.error is None:
            if type(completion.value) is not ProcessInterruptionClosure:
                raise RuntimeError("Process interruption closure lost its SQL result")
            expected = operation.intake.barrier
            if (
                completion.value.interruption_id != operation.opening.interruption_id
                or completion.value.closed_at != expected.when
                or completion.value.closed_cycle_id != expected.cycle_id
            ):
                raise RuntimeError(
                    "Process interruption closure result does not match intake"
                )
            self._closure = completion.value
        return outcome

    def dispatch(
        self, host: SQLiteWriterHost, *, retry_failed: bool = False
    ) -> WriterAttempt[ProcessInterruptionOpening]:
        if self._opening is not None or self._active is not None:
            raise RuntimeError("Startup interruption is ready or already dispatched")
        operation = OpenStartupInterruption()

        def write(connection):
            result = operation(connection)
            return TransactionResult(result, result.opened)

        attempt = host.dispatch(
            "process_interruption", write, write_pending=True, retry_failed=retry_failed
        )
        self._active = (host, attempt)
        return attempt

    def settle(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[ProcessInterruptionOpening],
        completion: WriterCompletion[ProcessInterruptionOpening],
    ) -> DurableWriteOutcome | None:
        if (
            self._active is None
            or self._active[0] is not host
            or self._active[1] is not attempt
        ):
            raise RuntimeError("Startup interruption attempt is not current")
        outcome = host.settle(
            attempt, completion, retained=completion.error is not None
        )
        self._active = None
        if completion.error is None:
            if type(completion.value) is not ProcessInterruptionOpening:
                raise RuntimeError("Startup interruption lost its SQL result")
            ProcessInterruptionOpening.__post_init__(completion.value)
            self._opening = completion.value
        return outcome
