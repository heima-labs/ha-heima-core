"""Process-local scheduling and due state for indexed record retention."""

from collections.abc import Callable
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal, cast

from ..contracts.deadlines import Unrepresentable
from ..contracts.instants import EvidenceInstant
from ..contracts.timing import AtJob
from ..storage.retention_due import (
    RetentionDue,
    earliest_evictable_instants,
    evictable_instant,
    read_retention_due,
)
from ..storage.retention_steps import (
    CountRetentionStep,
    MeasureRetentionFootprint,
    RetentionStepResult,
    TimeRetentionStep,
    WatermarkRetentionStep,
)
from ..storage.sqlite_queue_attempt_batch import QueueBatchRetentionResult
from ..storage.sqlite_retention_time_floors import RetentionTypeWindow
from ..storage.writer_host import TransactionResult
from .clock import ExecutionClockReading
from .timing import AtJobScheduler

OWNER = "retention_maintenance"
JOB_ID = "retention_maintenance"


@dataclass(frozen=True, slots=True)
class RetentionArmResult:
    types: tuple[RetentionTypeWindow, ...]
    instants: tuple[tuple[str, EvidenceInstant], ...]
    due: RetentionDue


def read_retention_arm(connection: Connection, *, include_due: bool = True) -> RetentionArmResult:
    if not connection.in_transaction:
        raise RuntimeError("Retention arm requires an explicit transaction")
    types = tuple(
        RetentionTypeWindow(row[0], ())
        for row in connection.execute("SELECT fact_type FROM fact_type_retention_counters_v1")
    )
    return RetentionArmResult(
        types,
        earliest_evictable_instants(connection, types),
        read_retention_due(connection) if include_due else RetentionDue((), False),
    )


@dataclass(frozen=True, slots=True)
class MaintenanceTurn:
    phase: Literal["arm", "time", "count", "measure", "watermark"]
    operation: Callable[[Connection], RetentionArmResult | RetentionStepResult | bool]
    write_pending: bool


def retention_transaction(
    turn: MaintenanceTurn, connection: Connection
) -> TransactionResult[RetentionArmResult | RetentionStepResult | bool]:
    """Report mutation of this one turn to the writer host."""
    result = turn.operation(connection)
    if turn.phase == "arm":
        changed = False
    elif turn.phase == "measure":
        changed = bool(result)
    else:
        changed = cast(RetentionStepResult, result).deleted > 0
    return TransactionResult(result, changed)


class RetentionMaintenanceOwner:
    """One AtJob and bounded time/count/watermark writer turns."""

    def __init__(
        self,
        scheduler: AtJobScheduler,
        read_execution: Callable[[], ExecutionClockReading],
        request_writer: Callable[[], None],
    ) -> None:
        self._scheduler = scheduler
        self._read_execution = read_execution
        self._request_writer = request_writer
        self._types: tuple[RetentionTypeWindow, ...] = ()
        self._deadline: EvidenceInstant | None = None
        self._arm_revision = 0
        self._arm_due = False
        self._arm_read_due = False
        self._time_running = False
        self._time_cursor: str | None = None
        self._count_due: set[str] = set()
        self._watermark_due = False
        self._watermark_above = False
        self._measure_due = False

    @property
    def due(self) -> bool:
        return bool(self._arm_due or self._time_running or self._count_due or self._watermark_due)

    def request_arm(self, *, include_due: bool = False) -> None:
        self._arm_due = True
        self._arm_read_due = self._arm_read_due or include_due
        self._request_writer()

    def on_batch(self, result: QueueBatchRetentionResult) -> None:
        self._count_due.update(result.count_due_types)
        self._report_watermark(result.watermark_due)
        requirements = {item.fact_type: item.requirements for item in self._types}
        for fact_type, when in result.newly_evictable:
            instant = evictable_instant(when, requirements.get(fact_type, ()))
            if not isinstance(instant, Unrepresentable):
                if not self._time_running and (self._deadline is None or instant < self._deadline):
                    self._schedule(instant)

    def _report_watermark(self, due: bool) -> None:
        if due and not self._watermark_above:
            self._measure_due = True
        self._watermark_above = due
        self._watermark_due = due
        if not due:
            self._measure_due = False

    def _schedule(self, instant: EvidenceInstant | None) -> None:
        self._arm_revision += 1
        self._deadline = instant
        if instant is None:
            self._scheduler.cancel(OWNER, JOB_ID)
            return
        job = AtJob(JOB_ID, OWNER, instant, OWNER, "elapsed")
        revision = self._arm_revision
        self._scheduler.register(
            job, self._read_execution(), lambda delivered: self._time_due(delivered, revision)
        )

    def _time_due(self, job: AtJob, revision: int) -> None:
        if revision != self._arm_revision or job.due != self._deadline:
            return
        self._scheduler.cancel(OWNER, JOB_ID)
        self._deadline = None
        self._time_running = True
        self._time_cursor = None
        self._request_writer()

    def next_turn(self) -> MaintenanceTurn | None:
        if self._time_running:
            return MaintenanceTurn(
                "time",
                TimeRetentionStep(
                    self._read_execution().cycle_instant, self._types, self._time_cursor
                ),
                True,
            )
        if self._count_due:
            return MaintenanceTurn("count", CountRetentionStep(), True)
        if self._watermark_due:
            if self._measure_due:
                return MaintenanceTurn("measure", MeasureRetentionFootprint(), True)
            return MaintenanceTurn("watermark", WatermarkRetentionStep(measure=False), True)
        if self._arm_due:
            return MaintenanceTurn(
                "arm",
                lambda connection: read_retention_arm(connection, include_due=self._arm_read_due),
                False,
            )
        return None

    def settled(
        self, turn: MaintenanceTurn, result: RetentionArmResult | RetentionStepResult | bool
    ) -> None:
        if turn.phase == "arm":
            assert isinstance(result, RetentionArmResult)
            self._types = result.types
            self._arm_due = False
            if self._arm_read_due:
                self._count_due.update(result.due.count_types)
                self._report_watermark(result.due.watermark)
            self._arm_read_due = False
            self._schedule(min((instant for _, instant in result.instants), default=None))
            return
        if turn.phase == "measure":
            self._measure_due = False
            if not result:
                self._watermark_due = False
                self._watermark_above = False
            return
        assert isinstance(result, RetentionStepResult)
        if turn.phase == "time":
            self._time_cursor = result.stream_ref
            if result.stream_ref is None:
                self._time_running = False
                self._arm_due = True
        elif turn.phase == "count":
            if result.deleted == 0 or not result.limit_exceeded:
                self._count_due.clear()
                self._arm_due = True
        elif turn.phase == "watermark":
            if result.deleted == 0 or not result.limit_exceeded:
                self._watermark_due = False
                self._arm_due = True
            if not result.limit_exceeded:
                self._watermark_above = False
