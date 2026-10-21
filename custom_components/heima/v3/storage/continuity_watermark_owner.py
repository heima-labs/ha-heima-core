"""Match a complete accounting prefix to one durable watermark receipt."""

from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant
from ..runtime.persistence_health import DurableWriteOutcome
from .accounting_inventory import AccountingInventory
from .continuity_accounting import ContinuityAccountingBarrier
from .sqlite_continuity_watermark import (
    ContinuityWatermarkResult,
    ContinuityWatermarkWrite,
    compose_accounted_watermark,
)
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class ContinuityWatermarkOwner:
    """Persist only an accounted barrier; retain its exact intent across uncertainty.

    The caller owns the 60-second recurrence and the truth of producer inventory.
    This owner cannot discover an omitted independent audit or construct a failed
    hold audit. It never treats the watermark as healing a declared history gap.
    """

    def __init__(self, inventory: AccountingInventory, host: SQLiteWriterHost) -> None:
        if type(inventory) is not AccountingInventory:
            raise TypeError("Watermark owner requires its accounting inventory")
        if type(host) is not SQLiteWriterHost:
            raise TypeError("Watermark owner requires its serialized writer host")
        self._inventory = inventory
        self._host = host
        self._active: WriterAttempt[ContinuityWatermarkResult] | None = None
        self._pending: tuple[ContinuityAccountingBarrier, ContinuityWatermarkWrite] | None = None

    def dispatch(
        self,
        observed_at: EvidenceInstant,
        *,
        inventory_complete: bool,
        producer_blocked_at: EvidenceInstant | None,
    ) -> WriterAttempt[ContinuityWatermarkResult] | None:
        """Choose one current barrier, or wait for unresolved accepted work."""
        if self._active is not None:
            raise RuntimeError("Watermark write is already in flight")
        if self._pending is not None:
            raise RuntimeError("Retry the original uncertain watermark first")
        barrier = self._inventory.barrier(observed_at)
        operation = compose_accounted_watermark(
            barrier,
            self._inventory.ranges(),
            previously_accounted_through=self._inventory.retired_through,
            inventory_complete=inventory_complete,
            producer_blocked_at=producer_blocked_at,
        )
        if operation is None:
            return None
        self._pending = (barrier, operation)
        return self._submit(retry_failed=False)

    def retry(self) -> WriterAttempt[ContinuityWatermarkResult]:
        """Retry the same observed instant after failed or uncertain completion."""
        if self._active is not None:
            raise RuntimeError("Watermark write is already in flight")
        if self._pending is None:
            raise RuntimeError("No watermark write requires retry")
        return self._submit(retry_failed=True)

    def _submit(self, *, retry_failed: bool) -> WriterAttempt[ContinuityWatermarkResult]:
        assert self._pending is not None
        _barrier, operation = self._pending

        def write(connection: Connection) -> TransactionResult[ContinuityWatermarkResult]:
            result = operation(connection)
            return TransactionResult(result, result.advanced)

        attempt = self._host.dispatch(
            "continuity_watermark", write, write_pending=True, retry_failed=retry_failed
        )
        self._active = attempt
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[ContinuityWatermarkResult],
        completion: WriterCompletion[ContinuityWatermarkResult],
    ) -> DurableWriteOutcome | None:
        """Retire only the prefix of the exact write after its matched success."""
        if attempt is not self._active or self._pending is None:
            raise RuntimeError("Watermark attempt is not current")
        barrier, operation = self._pending
        outcome = self._host.settle(attempt, completion, retained=completion.error is not None)
        self._active = None
        if completion.error is not None:
            return outcome
        result = completion.value
        if (
            type(result) is not ContinuityWatermarkResult
            or result.observed_at != operation.observed_at
        ):
            raise RuntimeError("Watermark receipt differs from the original intent")
        self._inventory.retire_accounted_through(barrier.through_sequence)
        self._pending = None
        return outcome
