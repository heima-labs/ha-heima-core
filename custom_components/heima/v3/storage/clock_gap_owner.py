"""Coordinator clock-gap intents with exact durable boundary settlement."""

from collections import deque
from dataclasses import dataclass, replace
from sqlite3 import Connection

from ..contracts.payloads import freeze_persisted_projection
from ..runtime.clock import ClockComparison, CycleTick
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.timing_clock import ClockRearmFault
from .accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingItem,
    AccountingResolution,
)
from .clock_gaps import ClockGapBoundaryReceipt, ClockGapDurability
from .sqlite_clock_gaps import ClockGapBoundaryWrite
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


@dataclass(frozen=True, slots=True)
class ClockGapDiagnostic:
    gap_id: str
    direction: str
    size_ns: int
    detection_point: str
    wall_behind_floor: bool
    end_rule: str
    rearmed_jobs: tuple[tuple[str, str], ...] = ()
    rearm_failures: tuple[tuple[str, str, str], ...] = ()


class ClockGapOwner:
    """Keep each correction independent until its opening and end are acknowledged.

    Clock observation and end detection are synchronous and do no I/O. The
    owning HA coordinator dispatches pending SQL outside the cycle/command
    path. All accepted boundaries register a continuity obligation before
    entering the pending queue, including those found at a periodic check.
    """

    def __init__(self, run_id: str, inventory: AccountingInventory, host: SQLiteWriterHost) -> None:
        if not run_id:
            raise ValueError("Clock gap owner needs a nonempty run id")
        freeze_persisted_projection({"run_id": run_id})
        self._run_id = run_id
        self._inventory = inventory
        self._host = host
        self._next_id = 0
        self._gaps: dict[str, ClockGapDurability] = {}
        self._diagnostics: dict[str, ClockGapDiagnostic] = {}
        self._last_comparison: ClockComparison | None = None
        self._last_gap_id: str | None = None
        self._closing_queued: set[str] = set()
        self._pending: deque[tuple[ClockGapBoundaryWrite, AccountingItem]] = deque()
        self._active: WriterAttempt[AccountedSQLResult] | None = None

    @property
    def durabilities(self) -> tuple[ClockGapDurability, ...]:
        return tuple(self._gaps.values())

    @property
    def diagnostics(self) -> tuple[ClockGapDiagnostic, ...]:
        return tuple(self._diagnostics.values())

    @property
    def pending_boundaries_acknowledged(self) -> bool:
        return not self._pending and self._active is None

    def observe(self, comparison: ClockComparison) -> None:
        self._last_comparison = comparison
        self._last_gap_id = None
        gap = comparison.gap
        if gap is None:
            return
        self._next_id += 1
        gap_id = f"{self._run_id}:{self._next_id}"
        self._last_gap_id = gap_id
        size = comparison.adjustment_ns
        if size is None:
            size = comparison.bootstrap_offset_ns
        assert size is not None and comparison.discontinuity is not None
        assert comparison.detection_point is not None
        self._diagnostics[gap_id] = ClockGapDiagnostic(
            gap_id,
            comparison.discontinuity,
            abs(size),
            comparison.detection_point,
            comparison.wall_behind_floor,
            "wall_clock_exceeds_floor"
            if gap.await_floor_recovery
            else "first_cycle_after_detection",
        )
        state = ClockGapDurability(gap_id, gap, True, False, None, None)
        self._queue(ClockGapBoundaryWrite(gap_id, "opening", gap.start, True))
        self._gaps[gap_id] = state
        if gap.end is not None:
            self._queue(ClockGapBoundaryWrite(gap_id, "closing", gap.end, False))
            self._closing_queued.add(gap_id)

    def record_rearm(
        self,
        comparison: ClockComparison,
        rearmed_jobs: tuple[tuple[str, str], ...],
        failures: tuple[ClockRearmFault, ...],
    ) -> None:
        if comparison is not self._last_comparison or self._last_gap_id is None:
            return
        gap_id = self._last_gap_id
        self._diagnostics[gap_id] = replace(
            self._diagnostics[gap_id],
            rearmed_jobs=rearmed_jobs,
            rearm_failures=tuple(
                (fault.job.owner, fault.job.job_id, fault.error_type) for fault in failures
            ),
        )

    def finish_at_cycle(self, tick: CycleTick) -> None:
        for gap_id, state in tuple(self._gaps.items()):
            if gap_id in self._closing_queued:
                continue
            finished = state.gap if state.gap.end is not None else state.gap.finish(tick)
            if finished.end is None:
                continue
            self._gaps[gap_id] = replace(state, gap=finished)
            self._queue(ClockGapBoundaryWrite(gap_id, "closing", finished.end, False))
            self._closing_queued.add(gap_id)

    def _queue(self, operation: ClockGapBoundaryWrite) -> None:
        item = self._inventory.register("continuity")
        self._pending.append((operation, item))

    def dispatch(self, *, retry_failed: bool = False) -> WriterAttempt[AccountedSQLResult] | None:
        if self._active is not None:
            raise RuntimeError("Clock boundary attempt is already active")
        if not self._pending:
            return None
        operation, item = self._pending[0]
        resolution = AccountingResolution(item, "written")

        def write(connection: Connection) -> TransactionResult[AccountedSQLResult]:
            cursor = connection.execute(
                "SELECT 1 FROM clock_gap_boundaries_v1 WHERE gap_id = ? AND boundary = ?",
                (operation.gap_id, operation.boundary),
            )
            try:
                existed = cursor.fetchone() is not None
            finally:
                cursor.close()
            operation(connection)
            return TransactionResult(AccountedSQLResult((resolution,)), not existed)

        attempt = self._inventory.dispatch(
            self._host,
            "clock_boundary",
            (resolution,),
            write,
            retry_failed=retry_failed,
        )
        self._active = attempt
        return attempt

    def settle(
        self,
        attempt: WriterAttempt[AccountedSQLResult],
        completion: WriterCompletion[AccountedSQLResult],
    ) -> DurableWriteOutcome | None:
        if self._active is not attempt or not self._pending:
            raise RuntimeError("Clock boundary attempt is not current")
        operation, _item = self._pending[0]
        outcome = self._inventory.settle(
            self._host, attempt, completion, retained=completion.error is not None
        )
        self._active = None
        if completion.error is not None:
            return outcome
        self._pending.popleft()
        state = self._gaps[operation.gap_id]
        matched = ClockGapBoundaryReceipt(
            operation.gap_id, operation.boundary, operation.when, operation.includes_boundary
        )
        self._gaps[operation.gap_id] = (
            replace(state, opening_receipt=matched)
            if operation.boundary == "opening"
            else replace(state, closing_receipt=matched)
        )
        return outcome
