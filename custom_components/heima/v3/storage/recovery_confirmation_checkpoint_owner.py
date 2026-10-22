"""Immediate confirmation checkpoint before request publication or approval dispatch."""

from sqlite3 import Connection

from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.recovery_confirmation import (
    ApprovedRecoveryDispatch,
    PendingRecoveryTransition,
    RecoveryConfirmationOccurrence,
    RecoveryConfirmationOwner,
    confirmation_occurrence,
)
from .sqlite_recovery_confirmation import WriteRecoveryConfirmationTransition
from .writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)


class RecoveryConfirmationCheckpointOwner:
    """Settle an exact SQL attempt before exposing its occurrence or dispatch token."""

    def __init__(self, host: SQLiteWriterHost, owner: RecoveryConfirmationOwner) -> None:
        if type(host) is not SQLiteWriterHost:
            raise TypeError("Recovery confirmation needs the shared writer host")
        if type(owner) is not RecoveryConfirmationOwner:
            raise TypeError("Recovery confirmation needs its request owner")
        self._host = host
        self._owner = owner
        self._active: WriterAttempt[bool] | None = None

    def dispatch(self, *, retry_failed: bool = False) -> WriterAttempt[bool]:
        if self._active is not None:
            raise RuntimeError("Recovery confirmation write is already active")
        pending = self._owner.retry_pending()
        if pending is None:
            raise RuntimeError("No recovery confirmation transition needs checkpoint")
        operation = WriteRecoveryConfirmationTransition(pending)

        def write(connection: Connection) -> TransactionResult[bool]:
            changed = operation(connection)
            return TransactionResult(changed, changed)

        attempt = self._host.dispatch(
            "recovery_checkpoint",
            write,
            write_pending=True,
            retry_failed=retry_failed,
        )
        self._active = attempt
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[bool],
        completion: WriterCompletion[bool],
    ) -> tuple[
        DurableWriteOutcome | None,
        RecoveryConfirmationOccurrence | None,
        ApprovedRecoveryDispatch | None,
    ]:
        if attempt is not self._active:
            raise RuntimeError("Recovery confirmation attempt is not current")
        pending: PendingRecoveryTransition | None = self._owner.retry_pending()
        if pending is None:
            raise RuntimeError("Recovery confirmation transition disappeared")
        outcome = self._host.settle(attempt, completion, retained=completion.error is not None)
        self._active = None
        if completion.error is not None:
            return outcome, None, None
        if type(completion.value) is not bool:
            raise RuntimeError("Recovery confirmation completion has no result")
        dispatch = self._owner.commit(pending)
        return outcome, confirmation_occurrence(pending), dispatch
