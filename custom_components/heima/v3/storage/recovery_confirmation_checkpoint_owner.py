"""Immediate confirmation checkpoint before request publication or approval dispatch."""

from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.recovery_confirmation import (
    ApprovedRecoveryDispatch,
    PendingRecoveryTransition,
    RecoveryConfirmationOccurrence,
    RecoveryConfirmationOwner,
    confirmation_declaration,
    confirmation_occurrence,
)
from ..runtime.response_ingress import ResponseIngress
from .recovery_checkpoint_owner import RecoveryCheckpointOwner
from .writer_host import WriterAttempt, WriterCompletion


class RecoveryConfirmationCheckpointOwner:
    """Settle an exact SQL attempt before exposing its occurrence or dispatch token."""

    def __init__(
        self,
        checkpoint: RecoveryCheckpointOwner,
        owner: RecoveryConfirmationOwner,
        ingress: ResponseIngress,
    ) -> None:
        if type(checkpoint) is not RecoveryCheckpointOwner:
            raise TypeError("Recovery confirmation needs the critical checkpoint owner")
        if type(owner) is not RecoveryConfirmationOwner:
            raise TypeError("Recovery confirmation needs its request owner")
        if type(ingress) is not ResponseIngress:
            raise TypeError("Recovery confirmation needs the shared response ingress")
        self._checkpoint = checkpoint
        self._owner = owner
        self._ingress = ingress
        self._active: WriterAttempt[bool] | None = None

    @property
    def checkpoint(self) -> RecoveryCheckpointOwner:
        return self._checkpoint

    def dispatch(self, *, retry_failed: bool = False) -> WriterAttempt[bool]:
        if self._active is not None:
            raise RuntimeError("Recovery confirmation write is already active")
        pending = self._owner.retry_pending()
        if pending is None:
            raise RuntimeError("No recovery confirmation transition needs checkpoint")
        attempt = (
            self._checkpoint.retry()
            if retry_failed
            else self._checkpoint.dispatch_immediate(pending.occurred_at, pending)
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
        outcome = self._checkpoint.settle(attempt, completion)
        self._active = None
        if completion.error is not None:
            return outcome, None, None
        if type(completion.value) is not bool:
            raise RuntimeError("Recovery confirmation completion has no result")
        if pending.request.state == "open":
            self._ingress.declare(
                confirmation_declaration(pending),
                monotonic_deadline_ns=pending.deadline_ns,
            )
        else:
            self._ingress.withdraw(pending.request.request_id)
        dispatch = self._owner.commit(pending)
        return outcome, confirmation_occurrence(pending), dispatch
