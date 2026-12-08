"""Process-local scheduling and due state for indexed record retention."""

from collections.abc import Callable
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal, TypeVar

from ..contracts.deadlines import Unrepresentable
from ..contracts.fact_state import FactIdentityKey
from ..contracts.instants import EvidenceInstant
from ..contracts.timing import AtJob
from ..storage.metadata_retention import (
    MetadataStepResult,
    ProcessMetadataStep,
    ProcessMetadataStepResult,
    ReadMetadataDiscardInstant,
    StreamMetadataStep,
)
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
    metadata_instant: EvidenceInstant | None = None


def read_retention_arm(
    connection: Connection,
    *,
    include_due: bool = True,
    baseline_keys: tuple[FactIdentityKey, ...] = (),
    current_interruption_id: int | None = None,
) -> RetentionArmResult:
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
        ReadMetadataDiscardInstant(types, baseline_keys, current_interruption_id)(connection),
    )


@dataclass(frozen=True, slots=True)
class MaintenanceTurn:
    phase: Literal[
        "arm", "time", "count", "measure", "watermark", "stream_metadata", "process_metadata"
    ]
    write_pending: bool
    transaction: Callable[[Connection], TransactionResult[Callable[[], None]]]


_Result = TypeVar(
    "_Result",
    RetentionArmResult,
    RetentionStepResult,
    MetadataStepResult,
    ProcessMetadataStepResult,
    bool,
)


def _turn(
    phase: Literal[
        "arm", "time", "count", "measure", "watermark", "stream_metadata", "process_metadata"
    ],
    operation: Callable[[Connection], _Result],
    write_pending: bool,
    settle: Callable[[_Result], None],
    mutated: Callable[[_Result], bool],
) -> MaintenanceTurn:
    def transaction(connection: Connection) -> TransactionResult[Callable[[], None]]:
        result = operation(connection)
        return TransactionResult(lambda: settle(result), mutated(result))

    return MaintenanceTurn(phase, write_pending, transaction)


def retention_transaction(
    turn: MaintenanceTurn, connection: Connection
) -> TransactionResult[Callable[[], None]]:
    """Report mutation of this one turn to the writer host."""
    return turn.transaction(connection)


class RetentionMaintenanceOwner:
    """One AtJob and bounded time/count/watermark writer turns."""

    def __init__(
        self,
        scheduler: AtJobScheduler,
        read_execution: Callable[[], ExecutionClockReading],
        request_writer: Callable[[], None],
        baseline_keys: Callable[[], tuple[FactIdentityKey, ...]] = lambda: (),
        current_interruption_id: Callable[[], int | None] = lambda: None,
        settle_discarded_epochs: Callable[[tuple[str, ...]], None] = lambda _ids: None,
    ) -> None:
        self._scheduler = scheduler
        self._read_execution = read_execution
        self._request_writer = request_writer
        self._baseline_keys = baseline_keys
        self._current_interruption_id = current_interruption_id
        self._settle_discarded_epochs = settle_discarded_epochs
        self._types: tuple[RetentionTypeWindow, ...] = ()
        self._deadline: EvidenceInstant | None = None
        self._arm_revision = 0
        self._arm_due = False
        self._arm_read_due = False
        self._time_running = False
        self._time_cursor: str | None = None
        self._metadata_running = False
        self._metadata_cursor: str | None = None
        self._process_metadata_due = False
        self._count_due: set[str] = set()
        self._watermark_due = False
        self._watermark_above = False
        self._storage_pressure = False
        self._measure_due = False
        self._closed = False

    def close(self) -> None:
        self._closed = True
        self._scheduler.cancel(OWNER, JOB_ID)

    @property
    def storage_pressure(self) -> bool:
        """L0 §9: a watermark step found nothing evictable above the watermark."""
        return self._storage_pressure

    @property
    def due(self) -> bool:
        return bool(
            self._arm_due
            or self._time_running
            or self._count_due
            or self._watermark_due
            or self._metadata_running
            or self._process_metadata_due
        )

    def request_arm(self, *, include_due: bool = False) -> None:
        if self._closed:
            return
        self._arm_due = True
        self._arm_read_due = self._arm_read_due or include_due
        self._request_writer()

    def on_batch(self, result: QueueBatchRetentionResult) -> None:
        if result.metadata_rearm:
            self.request_arm()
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
            self._storage_pressure = False

    def _schedule(self, instant: EvidenceInstant | None) -> None:
        if self._closed:
            return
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
        if self._closed:
            return
        if revision != self._arm_revision or job.due != self._deadline:
            return
        self._scheduler.cancel(OWNER, JOB_ID)
        self._deadline = None
        self._time_running = True
        self._time_cursor = None
        self._request_writer()

    def next_turn(self) -> MaintenanceTurn | None:
        if self._time_running:
            return _turn(
                "time",
                TimeRetentionStep(
                    self._read_execution().cycle_instant, self._types, self._time_cursor
                ),
                True,
                self._settle_time,
                lambda result: result.deleted > 0,
            )
        if self._count_due:
            return _turn(
                "count",
                CountRetentionStep(),
                True,
                self._settle_count,
                lambda result: result.deleted > 0,
            )
        if self._watermark_due:
            if self._measure_due:
                return _turn(
                    "measure", MeasureRetentionFootprint(), True, self._settle_measure, bool
                )
            return _turn(
                "watermark",
                WatermarkRetentionStep(),
                True,
                self._settle_watermark,
                lambda result: result.deleted > 0,
            )
        if self._metadata_running:
            return _turn(
                "stream_metadata",
                StreamMetadataStep(
                    self._read_execution().cycle_instant, self._types, self._metadata_cursor
                ),
                True,
                self._settle_stream_metadata,
                lambda result: result.deleted > 0,
            )
        if self._process_metadata_due:
            return _turn(
                "process_metadata",
                ProcessMetadataStep(
                    self._read_execution().cycle_instant,
                    self._types,
                    self._baseline_keys(),
                    self._current_interruption_id(),
                ),
                True,
                self._settle_process_metadata,
                lambda result: result.deleted > 0,
            )
        if self._arm_due:
            baseline_keys = self._baseline_keys()
            interruption_id = self._current_interruption_id()
            return _turn(
                "arm",
                lambda connection: read_retention_arm(
                    connection,
                    include_due=self._arm_read_due,
                    baseline_keys=baseline_keys,
                    current_interruption_id=interruption_id,
                ),
                False,
                self._settle_arm,
                lambda _result: False,
            )
        return None

    def settled(self, turn: MaintenanceTurn, settle: Callable[[], None]) -> None:
        settle()

    def _settle_arm(self, result: RetentionArmResult) -> None:
        self._types = result.types
        self._arm_due = False
        if self._arm_read_due:
            self._count_due.update(result.due.count_types)
            self._report_watermark(result.due.watermark)
        self._arm_read_due = False
        instants = [instant for _, instant in result.instants]
        if result.metadata_instant is not None:
            instants.append(result.metadata_instant)
        self._schedule(min(instants, default=None))

    def _settle_measure(self, result: bool) -> None:
        self._measure_due = False
        if not result:
            self._watermark_due = False
            self._watermark_above = False
            self._storage_pressure = False

    def _settle_time(self, result: RetentionStepResult) -> None:
        self._time_cursor = result.stream_ref
        if result.stream_ref is None:
            self._time_running = False
            self._metadata_running = True

    def _settle_stream_metadata(self, result: MetadataStepResult) -> None:
        self._metadata_cursor = result.stream_ref
        if result.stream_ref is None:
            self._metadata_running = False
            self._process_metadata_due = True

    def _settle_process_metadata(self, result: ProcessMetadataStepResult) -> None:
        self._settle_discarded_epochs(result.discarded_epoch_ids)
        self._process_metadata_due = False
        self._arm_due = True

    def _settle_count(self, result: RetentionStepResult) -> None:
        if result.deleted == 0 or not result.limit_exceeded:
            self._count_due.clear()
            self._arm_due = True

    def _settle_watermark(self, result: RetentionStepResult) -> None:
        if not result.limit_exceeded:
            self._storage_pressure = False
        elif result.deleted == 0:
            self._storage_pressure = True
        if result.deleted == 0 or not result.limit_exceeded:
            self._watermark_due = False
            self._arm_due = True
