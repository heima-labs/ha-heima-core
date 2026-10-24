"""Matched durable handoff for one household declaration SQL command."""

from sqlite3 import Connection

from ..runtime.persistence_health import DurableWriteOutcome
from .sqlite_household_declarations import DeclarationWriteResult, WriteHouseholdDeclaration
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class HouseholdDeclarationWriter:
    """Expose command results only after the shared writer settles its commit."""

    def __init__(self, host: SQLiteWriterHost) -> None:
        if type(host) is not SQLiteWriterHost:
            raise TypeError("Household declarations need the shared SQLite writer host")
        self._host = host
        self._active: WriterAttempt[DeclarationWriteResult] | None = None
        self._pending: WriteHouseholdDeclaration | None = None

    def dispatch(
        self, operation: WriteHouseholdDeclaration, *, retry_failed: bool = False
    ) -> WriterAttempt[DeclarationWriteResult]:
        if self._active is not None:
            raise RuntimeError("Household declaration write is already active")
        if type(operation) is not WriteHouseholdDeclaration:
            raise TypeError("Household declaration writer needs a prepared SQL command")
        operation.__post_init__()
        if self._pending is not None and operation != self._pending:
            raise RuntimeError("Settle the retained household declaration before another command")
        if self._pending is not None and not retry_failed:
            raise RuntimeError("Retry the retained household declaration explicitly")

        def write(connection: Connection) -> TransactionResult[DeclarationWriteResult]:
            result = operation(connection)
            return TransactionResult(result, result.inserted)

        attempt = self._host.dispatch(
            "household_declaration", write, write_pending=True, retry_failed=retry_failed
        )
        self._pending = operation
        self._active = attempt
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[DeclarationWriteResult],
        completion: WriterCompletion[DeclarationWriteResult],
    ) -> tuple[DurableWriteOutcome | None, DeclarationWriteResult | None]:
        if attempt is not self._active:
            raise RuntimeError("Household declaration attempt is not current")
        outcome = self._host.settle(attempt, completion, retained=completion.error is not None)
        self._active = None
        if completion.error is not None:
            return outcome, None
        result = completion.value
        if type(result) is not DeclarationWriteResult:
            raise RuntimeError("Household declaration completion has no typed result")
        self._pending = None
        return outcome, result

    def abandon_failed(self) -> WriteHouseholdDeclaration:
        """Release a settled rejected command; caller owns health/audit disposition."""
        if self._active is not None or self._pending is None:
            raise RuntimeError("No settled failed household declaration to abandon")
        pending = self._pending
        self._pending = None
        return pending
