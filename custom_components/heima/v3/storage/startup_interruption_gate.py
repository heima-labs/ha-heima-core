"""Startup read gate backed by a matched durable interruption opening."""

from ..runtime.persistence_health import DurableWriteOutcome
from .sqlite_process_interruption import OpenHardCrashInterruption, ProcessInterruptionOpening
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class StartupInterruptionGate:
    """Keep historical completeness unavailable until startup opening COMMIT.

    The historical read adapter must call require_durable_opening before using
    any continuity evidence. A null start remains unknown even after COMMIT.
    """

    def __init__(self) -> None:
        self._active: tuple[SQLiteWriterHost, WriterAttempt[ProcessInterruptionOpening]] | None = (
            None
        )
        self._opening: ProcessInterruptionOpening | None = None

    @property
    def ready(self) -> bool:
        return self._opening is not None

    def require_durable_opening(self) -> ProcessInterruptionOpening:
        if self._opening is None:
            raise RuntimeError("Startup interruption opening is not durable")
        return self._opening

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
        if self._active is None or self._active[0] is not host or self._active[1] is not attempt:
            raise RuntimeError("Startup interruption attempt is not current")
        outcome = host.settle(attempt, completion, retained=completion.error is not None)
        self._active = None
        if completion.error is None:
            if type(completion.value) is not ProcessInterruptionOpening:
                raise RuntimeError("Startup interruption lost its SQL result")
            ProcessInterruptionOpening.__post_init__(completion.value)
            self._opening = completion.value
        return outcome
