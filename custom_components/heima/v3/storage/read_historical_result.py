"""Read every required historical proof in one SQLite transaction."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.history_intervals import HistoryInterval
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .historical_result import HistoricalReadResult, assemble_historical_result
from .history_record_selection import ReadHistoryRecords
from .process_interruption_history import ReadProcessInterruptionCoverage
from .read_clock_gap_coverage import ReadClockGapCoverage
from .read_continuity_watermark import ReadContinuityWatermarkCoverage
from .read_global_queue_coverage import ReadGlobalQueueCoverage
from .read_stream_queue_losses import ReadStreamQueueLossCoverage
from .sqlite_retention_markers import ReadEarlyPruningMarkers
from .sqlite_retention_time_floors import ReadRetentionTimeFloors
from .sqlite_source_age_gaps import ReadSourceAgeGaps


@dataclass(frozen=True, slots=True)
class ReadHistoricalResult:
    """Compose staged read proofs against the same committed database snapshot.

    The caller owns staged binding inventory and matched acknowledgement state
    supplied to each partial reader. A pending boundary must be passed as
    unacknowledged even when its row happens to be visible in SQLite.
    """

    request: HistoryInterval
    required_streams: tuple[LossStreamBinding, ...]
    records: ReadHistoryRecords
    process: ReadProcessInterruptionCoverage
    continuity: ReadContinuityWatermarkCoverage
    clock: ReadClockGapCoverage
    ordinary_queue: ReadStreamQueueLossCoverage
    global_queue: ReadGlobalQueueCoverage
    source_age: ReadSourceAgeGaps
    time_floors: ReadRetentionTimeFloors
    early_pruning: ReadEarlyPruningMarkers

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Historical read requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        validate_loss_stream_bindings(self.required_streams)
        expected = {item.stream_ref: item for item in self.required_streams}
        readers = (
            (self.records, ReadHistoryRecords),
            (self.process, ReadProcessInterruptionCoverage),
            (self.continuity, ReadContinuityWatermarkCoverage),
            (self.clock, ReadClockGapCoverage),
            (self.ordinary_queue, ReadStreamQueueLossCoverage),
            (self.global_queue, ReadGlobalQueueCoverage),
            (self.source_age, ReadSourceAgeGaps),
            (self.time_floors, ReadRetentionTimeFloors),
            (self.early_pruning, ReadEarlyPruningMarkers),
        )
        for reader, kind in readers:
            if type(reader) is not kind:
                raise TypeError("Historical read requires concrete partial readers")
        for reader in (
            self.records,
            self.process,
            self.continuity,
            self.clock,
            self.ordinary_queue,
            self.global_queue,
            self.source_age,
        ):
            if reader.request != self.request:
                raise ValueError("Historical partial reader has a different request")
        for reader in (
            self.records,
            self.ordinary_queue,
            self.global_queue,
            self.source_age,
            self.early_pruning,
        ):
            if {item.stream_ref: item for item in reader.required_streams} != expected:
                raise ValueError("Historical partial reader has different required streams")
        self.time_floors.__post_init__()
        if {item.fact_type for item in self.time_floors.types} != {
            item.fact_type for item in expected.values()
        }:
            raise ValueError("Historical retention types do not match required streams")

    def __call__(self, connection: Connection) -> HistoricalReadResult:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Historical read requires one explicit transaction")
        selected = self.records(connection)
        process = self.process(connection)
        continuity = self.continuity(connection)
        clock = self.clock(connection)
        ordinary = self.ordinary_queue(connection)
        global_ = self.global_queue(connection)
        source_age = self.source_age(connection)
        floors = self.time_floors(connection)
        early = self.early_pruning(connection)
        return assemble_historical_result(
            self.request,
            self.required_streams,
            selected,
            floors,
            early,
            source_age,
            process=process,
            continuity=continuity,
            clock=clock,
            ordinary_queue=ordinary,
            global_queue=global_,
        )
