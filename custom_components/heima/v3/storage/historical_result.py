"""Compose one bounded historical result from independently proven evidence."""

from dataclasses import dataclass

from ..contracts.history_intervals import HistoryInterval
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..contracts.observation import ObservationCoverage, combine_observation_coverage
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from .history_record_selection import SelectedHistoryStream
from .retention_coverage import (
    RetentionCoverage,
    RetentionStreamEvidence,
    assess_retention_coverage,
)
from .source_availability import assess_source_availability
from .sqlite_retention_markers import EarlyPruningEvidence
from .sqlite_source_age_gaps import SourceAgeGapEvidence


@dataclass(frozen=True, slots=True)
class HistoricalReadResult:
    records: tuple[HouseFact, ...]
    retention_coverage: RetentionCoverage
    observation_coverage: ObservationCoverage

    def __post_init__(self) -> None:
        if type(self.records) is not tuple or any(
            type(fact) is not HouseFact for fact in self.records
        ):
            raise TypeError("Historical result requires immutable HouseFacts")
        if self.retention_coverage not in ("complete", "truncated"):
            raise ValueError("Historical retention coverage is unknown")
        ObservationCoverage.__post_init__(self.observation_coverage)


def assemble_historical_result(
    request: HistoryInterval,
    required_streams: tuple[LossStreamBinding, ...],
    selected: tuple[SelectedHistoryStream, ...],
    time_floors: tuple[tuple[str, EvidenceInstant], ...],
    early_pruning: EarlyPruningEvidence,
    source_age: SourceAgeGapEvidence,
    *,
    process: ObservationCoverage,
    continuity: ObservationCoverage,
    clock: ObservationCoverage,
    ordinary_queue: ObservationCoverage,
    global_queue: ObservationCoverage,
) -> HistoricalReadResult:
    """Merge request-scoped partial proof without inventing missing evidence."""
    if not isinstance(request, HistoryInterval):
        raise TypeError("Historical result requires a bounded request")
    HistoryInterval.__post_init__(request)
    validate_loss_stream_bindings(required_streams)
    if type(selected) is not tuple:
        raise TypeError("Historical selection requires an immutable tuple")
    required = {item.stream_ref: item for item in required_streams}
    chosen = {item.binding.stream_ref: item for item in selected}
    if len(chosen) != len(selected) or set(chosen) != set(required):
        raise ValueError("Historical selection does not match required streams")
    for ref, stream in chosen.items():
        if type(stream) is not SelectedHistoryStream or stream.binding != required[ref]:
            raise ValueError("Historical selection has a different stream identity")
    if type(time_floors) is not tuple or type(early_pruning) is not EarlyPruningEvidence:
        raise TypeError("Historical retention needs typed durable evidence")
    if type(source_age) is not SourceAgeGapEvidence:
        raise TypeError("Historical source gaps need typed durable evidence")
    floors = dict(time_floors)
    markers = dict(early_pruning.markers)
    if len(floors) != len(time_floors) or len(markers) != len(early_pruning.markers):
        raise ValueError("Historical metadata has duplicate identities")
    retention_inputs = tuple(
        RetentionStreamEvidence(
            stream.binding,
            floors.get(stream.binding.fact_type),
            markers.get(stream.binding.stream_ref),
            None if stream.predecessor is None else stream.predecessor.fact.when,
        )
        for stream in selected
    )
    metadata_trustworthy = early_pruning.metadata_trustworthy and set(required) <= set(markers)
    retention = assess_retention_coverage(
        request, retention_inputs, metadata_trustworthy=metadata_trustworthy
    )
    source = assess_source_availability(
        request,
        selected,
        source_age.gaps,
        metadata_trustworthy=source_age.metadata_trustworthy,
    )
    observation = combine_observation_coverage(
        process, (continuity, clock, ordinary_queue, global_queue, source)
    )
    rows = []
    for stream in selected:
        if stream.predecessor is not None:
            rows.append(stream.predecessor)
        rows.extend(stream.records)
    rows.sort(key=lambda row: (row.fact.when, row.order.cycle_id, row.order.ordinal, row.run_id))
    return HistoricalReadResult(tuple(row.fact for row in rows), retention, observation)
