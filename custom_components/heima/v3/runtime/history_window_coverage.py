"""Certify staged short-term history from explicit in-process continuity evidence."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.history_intervals import HistoryInterval
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.observation import combine_observation_coverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from .event_buffer import EventOccurrenceBuffer
from .frozen_history_capture import HistoryWindowEvidence
from .history_view_requirement_staging import (
    BufferStream,
    EventBufferStream,
    StagedHistoryViewRequirement,
    StateBufferStream,
)
from .state_acceptance import AcceptedStateTransition
from .state_buffer import StateTransitionBuffer


@dataclass(frozen=True, slots=True)
class HistoryContinuityEvidence:
    """Exhaustive bounded gap snapshots supplied by the in-process owner.

    `observing_since` is the earliest instant for which this process can attest
    intake continuity. Neither an empty gap list nor a retained record implies
    that boundary. The owner must include pending/unacknowledged boundaries as
    gaps, or set the corresponding metadata trust flag false.
    """

    observing_since: EvidenceInstant
    process_gaps: tuple[ObservationGap, ...]
    stream_gaps: Mapping[BufferStream, tuple[ObservationGap, ...]]
    process_metadata_trustworthy: bool
    stream_metadata_trustworthy: Mapping[BufferStream, bool]

    def __post_init__(self) -> None:
        parse_instant(self.observing_since)
        if type(self.process_gaps) is not tuple:
            raise TypeError("Process gaps must be immutable")
        for gap in self.process_gaps:
            if type(gap) is not ObservationGap:
                raise TypeError("Process gap must be typed")
            ObservationGap.__post_init__(gap)
        if not isinstance(self.stream_gaps, Mapping) or not isinstance(
            self.stream_metadata_trustworthy, Mapping
        ):
            raise TypeError("Stream coverage needs mappings")
        if type(self.process_metadata_trustworthy) is not bool:
            raise TypeError("Process metadata trust must be boolean")
        for stream, gaps in self.stream_gaps.items():
            if type(stream) not in (StateBufferStream, EventBufferStream):
                raise TypeError("Stream gap key must be typed")
            if type(gaps) is not tuple:
                raise TypeError("Stream gaps must be immutable")
            for gap in gaps:
                if type(gap) is not ObservationGap:
                    raise TypeError("Stream gap must be typed")
                ObservationGap.__post_init__(gap)
        if any(type(trust) is not bool for trust in self.stream_metadata_trustworthy.values()):
            raise TypeError("Stream metadata trust must be boolean")
        object.__setattr__(self, "stream_gaps", MappingProxyType(dict(self.stream_gaps)))
        object.__setattr__(
            self,
            "stream_metadata_trustworthy",
            MappingProxyType(dict(self.stream_metadata_trustworthy)),
        )


def _request(barrier: CycleInputBarrier, horizon: float, *, event: bool) -> HistoryInterval:
    numerator, denominator = Decimal(
        canonical_json_bytes(horizon).decode("ascii")
    ).as_integer_ratio()
    whole, remainder = divmod(numerator * 1_000_000, denominator)
    start = parse_instant(barrier.when) - timedelta(microseconds=whole)
    return HistoryInterval(format_instant(start), barrier.when, not event or bool(remainder), True)


def _unavailable_gaps(
    request: HistoryInterval,
    records: tuple[AcceptedStateTransition, ...],
) -> tuple[ObservationGap, ...]:
    """Project unavailable state epochs from accepted transitions in buffer order."""
    active: EvidenceInstant | None = None
    gaps: list[ObservationGap] = []
    for record in records:
        fact = record.fact
        if fact.when > request.end:
            break
        if fact.how.available:
            if active is not None and fact.when > active:
                gaps.append(
                    ObservationGap(
                        HistoryInterval(active, fact.when, True, False),
                        "required_stream_unavailable",
                    )
                )
            active = None
        elif active is None:
            active = fact.when
    if active is not None:
        gaps.append(
            ObservationGap(
                HistoryInterval(active, request.end, True, True),
                "required_stream_unavailable",
            )
        )
    return tuple(gaps)


def certify_history_windows(
    barrier: CycleInputBarrier,
    declarations: Mapping[str, tuple[StagedHistoryViewRequirement, ...]],
    continuity: HistoryContinuityEvidence,
    *,
    state_buffer: StateTransitionBuffer,
    event_buffer: EventOccurrenceBuffer,
) -> Mapping[str, HistoryWindowEvidence]:
    """Certify exact hot-history windows without a durable read or HA access.

    The owner serializes this call with append/maintenance at the cycle barrier.
    Effective buffer horizons prove ordinary in-process retention; a state
    timeline also needs its at-or-before-start record. Durable early-pruning
    markers concern separate historical SQL reads and do not prune these buffers.
    """
    if type(barrier) is not CycleInputBarrier or type(continuity) is not HistoryContinuityEvidence:
        raise TypeError("History certification needs barrier and continuity evidence")
    CycleInputBarrier.__post_init__(barrier)
    HistoryContinuityEvidence.__post_init__(continuity)
    if not isinstance(declarations, Mapping):
        raise TypeError("History certification needs declarations")
    if (
        type(state_buffer) is not StateTransitionBuffer
        or type(event_buffer) is not EventOccurrenceBuffer
    ):
        raise TypeError("History certification needs both exact buffers")
    if continuity.observing_since > barrier.when:
        raise ValueError("Observation begins after barrier")
    staged = tuple(item for items in declarations.values() for item in items)
    streams = {item.requirement.stream for item in staged}
    if (
        set(continuity.stream_gaps) != streams
        or set(continuity.stream_metadata_trustworthy) != streams
    ):
        raise ValueError("History certification needs exact stream continuity evidence")
    result: dict[str, HistoryWindowEvidence] = {}
    for item in staged:
        if type(item) is not StagedHistoryViewRequirement:
            raise TypeError("History certification needs staged requirements")
        requirement = item.requirement
        requirement.__post_init__()
        if requirement.requirement_id in result:
            raise ValueError("Duplicate history requirement id")
        stream = requirement.stream
        state = type(stream) is StateBufferStream
        request = _request(barrier, requirement.horizon.seconds, event=not state)
        process_gaps = list(continuity.process_gaps)
        if continuity.observing_since > request.start:
            process_gaps.append(
                ObservationGap(
                    HistoryInterval(request.start, continuity.observing_since, True, False),
                    "process_interruption",
                )
            )
        process = assess_observation_coverage(
            request,
            tuple(process_gaps),
            metadata_trustworthy=continuity.process_metadata_trustworthy,
        )
        selected_gaps = list(continuity.stream_gaps[stream])
        if state:
            assert type(stream) is StateBufferStream
            records = state_buffer.records(stream.key)
            selected_gaps.extend(_unavailable_gaps(request, records))
            retained = state_buffer.effective_horizon(stream.key)
            seed = any(record.fact.when <= request.start for record in records)
        else:
            assert type(stream) is EventBufferStream
            retained = event_buffer.effective_horizon(stream)
            seed = True
        stream_coverage = assess_observation_coverage(
            request,
            tuple(selected_gaps),
            metadata_trustworthy=continuity.stream_metadata_trustworthy[stream],
        )
        observation = combine_observation_coverage(process, (stream_coverage,))
        retention: Literal["complete", "truncated"] = (
            "complete" if retained.seconds >= requirement.horizon.seconds and seed else "truncated"
        )
        result[requirement.requirement_id] = HistoryWindowEvidence(retention, observation)
    return result
