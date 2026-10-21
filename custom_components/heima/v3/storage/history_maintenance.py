"""One ordered background transaction for A3 fact and metadata retention."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_key_json
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .count_pruning import CountPruneTypeResult, EnforceCountCeilings
from .global_retention_watermark import (
    DEFAULT_WATERMARK_BYTES,
    EnforceGlobalWatermark,
    GlobalWatermarkResult,
)
from .prune_historical_seeds import PruneHistoricalBaselineSeeds
from .prune_retention_metadata import PruneObsoleteEarlyMarkers
from .prune_source_age_gaps import PruneSourceAgeGaps
from .queued_fact_codec import FactValueDecoder
from .sqlite_retention_time_floors import RetentionTypeWindow
from .time_pruning import PruneExpiredFacts, TimePruneResult


@dataclass(frozen=True, slots=True)
class HistoryMaintenanceResult:
    time: TimePruneResult
    count: tuple[CountPruneTypeResult, ...]
    global_watermark: GlobalWatermarkResult
    historical_seeds_pruned: int
    early_markers_pruned: int
    source_age_gaps_pruned: int


@dataclass(frozen=True, slots=True)
class MaintainHistory:
    """Use the writer's single transaction; the HA scheduler remains external."""

    now: EvidenceInstant
    bindings: tuple[LossStreamBinding, ...]
    types: tuple[RetentionTypeWindow, ...]
    value_decoder: FactValueDecoder
    source_boundaries_acknowledged: bool
    count_limit: int = 50_000
    watermark_bytes: int = DEFAULT_WATERMARK_BYTES

    def __post_init__(self) -> None:
        parse_instant(self.now)
        validate_loss_stream_bindings(self.bindings)
        PruneExpiredFacts(self.now, self.types, self.value_decoder).__post_init__()
        staged_types = {item.fact_type for item in self.types}
        if staged_types != {item.fact_type for item in self.bindings}:
            raise ValueError("History maintenance lacks exact bound fact types")
        EnforceCountCeilings(
            tuple(item.fact_type for item in self.types), self.value_decoder, self.count_limit
        ).__post_init__()
        EnforceGlobalWatermark(self.value_decoder, self.watermark_bytes).__post_init__()
        if type(self.source_boundaries_acknowledged) is not bool:
            raise TypeError("Source boundary acknowledgement must be boolean")

    def __call__(self, connection: Connection) -> HistoryMaintenanceResult:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("History maintenance requires an explicit transaction")
        cursor = connection.execute(
            "SELECT stream_ref, kind, fact_type, where_key FROM loss_stream_bindings_v1"
        )
        try:
            durable = set(cursor)
        finally:
            cursor.close()
        staged = {
            (item.stream_ref, item.kind, item.fact_type, location_key_json(item.where))
            for item in self.bindings
        }
        if durable != staged:
            raise ValueError("History maintenance needs the exact durable stream inventory")
        state_streams = tuple(item for item in self.bindings if item.kind == "state")
        state_types = tuple(
            item for item in self.types if item.fact_type in {s.fact_type for s in state_streams}
        )
        time = PruneExpiredFacts(self.now, self.types, self.value_decoder)(connection)
        count = EnforceCountCeilings(
            tuple(item.fact_type for item in self.types), self.value_decoder, self.count_limit
        )(connection)
        global_watermark = EnforceGlobalWatermark(self.value_decoder, self.watermark_bytes)(
            connection
        )
        seeds = PruneHistoricalBaselineSeeds(self.now, state_streams, state_types)(connection)
        markers = PruneObsoleteEarlyMarkers(self.value_decoder)(connection)
        gaps = (
            PruneSourceAgeGaps(self.now, state_streams, state_types, True)(connection)
            if self.source_boundaries_acknowledged
            else 0
        )
        return HistoryMaintenanceResult(time, count, global_watermark, seeds, markers, gaps)
