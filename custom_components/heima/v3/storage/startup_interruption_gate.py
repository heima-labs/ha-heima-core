"""Startup read gate backed by a matched durable interruption opening."""

from ..contracts.history_intervals import HistoryInterval
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from ..runtime.intake_evidence import CompleteIntakeEvidence
from ..runtime.persistence_health import DurableWriteOutcome
from .process_interruption_history import ReadProcessInterruptionCoverage
from .sqlite_process_interruption import (
    CloseProcessInterruption,
    OpenHardCrashInterruption,
    ProcessInterruptionClosure,
    ProcessInterruptionOpening,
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

    def assess_process_coverage(
        self, request: HistoryInterval, *, metadata_trustworthy: bool
    ) -> ObservationCoverage:
        """Project this gap; the caller still proves other metadata exhaustive."""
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
        operation = OpenHardCrashInterruption()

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
