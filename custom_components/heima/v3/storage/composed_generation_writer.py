"""Matched durable handoff for a reviewed composed-generation command."""

from sqlite3 import Connection

from ..runtime.persistence_health import DurableWriteOutcome
from .sqlite_composed_generation import (
    ComposedGenerationWriteResult,
    ConfirmedComposedGenerationWrite,
    SystemComposedGenerationWrite,
)
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)


class ComposedGenerationWriter:
    """Expose a composed result only after the shared SQLite host settles it."""

    def __init__(self, host: SQLiteWriterHost) -> None:
        self._host = host
        self._active: WriterAttempt[ComposedGenerationWriteResult] | None = None
        self._pending: ConfirmedComposedGenerationWrite | SystemComposedGenerationWrite | None = (
            None
        )
        self._reopen_after_failure = False

    def dispatch(
        self,
        operation: ConfirmedComposedGenerationWrite | SystemComposedGenerationWrite,
        *,
        retry_failed: bool = False,
    ) -> WriterAttempt[ComposedGenerationWriteResult]:
        if self._active is not None:
            raise RuntimeError("Composed generation write is already active")
        operation.__post_init__()
        if self._pending is not None and operation != self._pending:
            raise RuntimeError("Settle the retained composition before another command")
        if self._pending is not None and not retry_failed:
            raise RuntimeError("Retry the retained composition explicitly")

        def write(
            connection: Connection,
        ) -> TransactionResult[ComposedGenerationWriteResult]:
            result = operation(connection)
            return TransactionResult(result, result.inserted)

        attempt = self._host.dispatch(
            "composed_generation",
            write,
            write_pending=True,
            retry_failed=retry_failed or self._reopen_after_failure,
        )
        self._reopen_after_failure = False
        self._pending = operation
        self._active = attempt
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[ComposedGenerationWriteResult],
        completion: WriterCompletion[ComposedGenerationWriteResult],
        *,
        retained: bool = True,
    ) -> tuple[DurableWriteOutcome | None, ComposedGenerationWriteResult | None]:
        if attempt is not self._active:
            raise RuntimeError("Composed generation attempt is not current")
        outcome = self._host.settle(
            attempt, completion, retained=retained and completion.error is not None
        )
        self._active = None
        if completion.error is not None:
            return outcome, None
        result = completion.value
        if result is None:
            raise RuntimeError("Composed completion has no typed result")
        self._pending = None
        return outcome, result

    def abandon_failed(
        self,
    ) -> ConfirmedComposedGenerationWrite | SystemComposedGenerationWrite:
        """Release a settled failed command; caller owns health disposition."""
        if self._active is not None or self._pending is None:
            raise RuntimeError("No settled failed composition to abandon")
        pending = self._pending
        self._pending = None
        self._reopen_after_failure = True
        return pending
