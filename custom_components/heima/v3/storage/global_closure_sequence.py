"""Coordinator-owned ordering of an accounted global close and later opening."""

from ..contracts.instants import EvidenceInstant
from ..runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from ..runtime.intake_evidence import CompleteIntakeEvidence
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.queue_loss import GlobalQueueLoss
from .cycle_append_accounting import FullCycleAppendSnapshot
from .sqlite_global_queue_closure import (
    GlobalEpochClosureWrite,
    compose_global_epoch_closure,
)
from .sqlite_global_queue_loss import GlobalEpochWrite, _epoch_id
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class GlobalClosureSequence:
    """Bind one proof, queue cut and exact serialized SQLite settlements.

    The caller still owns complete producer registration, the previous durable
    epoch ID, continuity-watermark gating and restart recovery. This object
    cannot publish historical completeness by itself.
    """

    def __init__(
        self,
        queue: FactRetryQueue,
        *,
        epoch_id: str,
        expected_loss: GlobalQueueLoss,
        intake: CompleteIntakeEvidence,
        snapshot: FullCycleAppendSnapshot,
        accounting_run_id: str,
        previously_accounted_through: int,
        inventory_complete: bool,
        producer_blocked_at: EvidenceInstant | None,
    ) -> None:
        if type(queue) is not FactRetryQueue:
            raise TypeError("Global closure requires its fact queue owner")
        closure = compose_global_epoch_closure(
            epoch_id=epoch_id,
            expected_loss=expected_loss,
            intake=intake,
            snapshot=snapshot,
            accounting_run_id=accounting_run_id,
            previously_accounted_through=previously_accounted_through,
            inventory_complete=inventory_complete,
            producer_blocked_at=producer_blocked_at,
        )
        queue.begin_global_closure(snapshot.completed, expected_loss)
        self._queue = queue
        self._closure: GlobalEpochClosureWrite = closure
        self._close_active: tuple[SQLiteWriterHost, WriterAttempt[bool]] | None = None
        self._open_active: tuple[SQLiteWriterHost, WriterAttempt[bool], FactQueueAttempt] | None = (
            None
        )
        self._closed = False
        self._next_epoch_id: str | None = None

    @property
    def opening_required(self) -> bool:
        return self._queue.new_epoch_opening_required

    def dispatch_close(
        self, host: SQLiteWriterHost, *, retry_failed: bool = False
    ) -> WriterAttempt[bool]:
        if self._closed or self._close_active is not None:
            raise RuntimeError("Global close is complete or already dispatched")

        def write(connection):
            changed = self._closure(connection)
            return TransactionResult(changed, changed)

        attempt = host.dispatch(
            "global_closure", write, write_pending=True, retry_failed=retry_failed
        )
        self._close_active = (host, attempt)
        return attempt

    def settle_close(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[bool],
        completion: WriterCompletion[bool],
        *,
        retained: bool,
    ) -> DurableWriteOutcome | None:
        if (
            self._close_active is None
            or self._close_active[0] is not host
            or self._close_active[1] is not attempt
        ):
            raise RuntimeError("Global close settlement is not current")
        outcome = host.settle(attempt, completion, retained=retained)
        self._close_active = None
        if completion.error is None:
            if type(completion.value) is not bool:
                raise RuntimeError("Global close lost its SQL result")
            self._queue.complete_global_closure()
            self._closed = True
        return outcome

    def dispatch_new_opening(
        self, host: SQLiteWriterHost, epoch_id: str, *, retry_failed: bool = False
    ) -> WriterAttempt[bool]:
        if not self._closed:
            raise RuntimeError("New global opening must follow a settled close")
        _epoch_id(epoch_id)
        if epoch_id == self._closure.epoch_id:
            raise ValueError("New global epoch requires a distinct ID")
        if self._next_epoch_id is not None and epoch_id != self._next_epoch_id:
            raise ValueError("New global epoch ID cannot change across retries")
        if self._open_active is not None:
            raise RuntimeError("New global opening is already dispatched")
        queue_attempt = self._queue.lease_new_epoch_opening()
        marker = queue_attempt.global_loss
        if marker is None:
            self._queue.retry(queue_attempt)
            raise RuntimeError("New global opening lost its queued marker")
        try:
            operation = GlobalEpochWrite(epoch_id, marker)
        except TypeError, ValueError:
            self._queue.retry(queue_attempt)
            raise

        def write(connection):
            changed = operation(connection)
            return TransactionResult(changed, changed)

        try:
            attempt = host.dispatch(
                "global_opening", write, write_pending=True, retry_failed=retry_failed
            )
        except RuntimeError, TypeError, ValueError:
            self._queue.retry(queue_attempt)
            raise
        self._next_epoch_id = epoch_id
        self._open_active = (host, attempt, queue_attempt)
        return attempt

    def settle_new_opening(
        self,
        host: SQLiteWriterHost,
        attempt: WriterAttempt[bool],
        completion: WriterCompletion[bool],
        *,
        retained: bool,
    ) -> DurableWriteOutcome | None:
        active = self._open_active
        if active is None or active[0] is not host or active[1] is not attempt:
            raise RuntimeError("New global opening settlement is not current")
        outcome = host.settle(attempt, completion, retained=retained)
        self._open_active = None
        if completion.error is None:
            if type(completion.value) is not bool:
                raise RuntimeError("New global opening lost its SQL result")
            self._queue.acknowledge(active[2])
        else:
            self._queue.retry(active[2])
        return outcome
