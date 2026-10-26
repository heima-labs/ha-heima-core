"""Capture staged short-term history streams at one cycle input barrier."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.instants import parse_instant
from ..contracts.observation import ObservationCoverage
from .event_buffer import EventOccurrenceBuffer
from .frozen_history_view import (
    CapturedHistoryRecord,
    CertifiedHistorySlice,
    FrozenHistoryView,
    freeze_history_view,
)
from .history_view_requirement_staging import (
    EventBufferStream,
    StagedHistoryViewRequirement,
    StateBufferStream,
)
from .state_buffer import StateTransitionBuffer


@dataclass(frozen=True, slots=True)
class HistoryWindowEvidence:
    """Coverage verdict from the owner of observation and retention metadata."""

    retention_coverage: Literal["complete", "truncated"]
    observation_coverage: ObservationCoverage

    def __post_init__(self) -> None:
        if type(self.retention_coverage) is not str or self.retention_coverage not in (
            "complete",
            "truncated",
        ):
            raise ValueError("History capture needs a retention coverage verdict")
        if type(self.observation_coverage) is not ObservationCoverage:
            raise TypeError("History capture needs observation coverage")
        ObservationCoverage.__post_init__(self.observation_coverage)


def _age_in_window(when: str, barrier_when: str, horizon_seconds: float) -> tuple[bool, bool]:
    """Return (at-or-after-start, strictly-after-start) on the microsecond grid."""
    age = parse_instant(barrier_when) - parse_instant(when)
    microseconds = (age.days * 86_400 + age.seconds) * 1_000_000 + age.microseconds
    numerator, denominator = Decimal(
        canonical_json_bytes(horizon_seconds).decode("ascii")
    ).as_integer_ratio()
    lhs = microseconds * denominator
    rhs = numerator * 1_000_000
    return lhs <= rhs, lhs < rhs


def capture_frozen_history_view(
    barrier: CycleInputBarrier,
    declarations: Mapping[str, tuple[StagedHistoryViewRequirement, ...]],
    evidence: Mapping[str, HistoryWindowEvidence],
    *,
    state_buffer: StateTransitionBuffer,
    event_buffer: EventOccurrenceBuffer,
) -> FrozenHistoryView:
    """Copy exactly declared buffer slices, then build consumer-scoped readers.

    The coordinator calls this at the barrier with an already composed and
    trustworthy coverage verdict per requirement. This adapter never infers
    continuity from missing records or opens the durable store.
    """
    if type(barrier) is not CycleInputBarrier:
        raise TypeError("History capture needs a cycle barrier")
    CycleInputBarrier.__post_init__(barrier)
    if not isinstance(declarations, Mapping) or not isinstance(evidence, Mapping):
        raise TypeError("History capture needs declaration and evidence mappings")
    if (
        type(state_buffer) is not StateTransitionBuffer
        or type(event_buffer) is not EventOccurrenceBuffer
    ):
        raise TypeError("History capture needs both short-term buffers")
    staged = tuple(item for items in declarations.values() for item in items)
    ids = tuple(item.requirement.requirement_id for item in staged)
    if len(set(ids)) != len(ids):
        raise ValueError("History capture has duplicate requirement ids")
    if set(evidence) != set(ids):
        raise ValueError("History capture needs exact coverage evidence for every requirement")
    captures: list[CertifiedHistorySlice] = []
    for item in staged:
        requirement = item.requirement
        verdict = evidence[requirement.requirement_id]
        if type(verdict) is not HistoryWindowEvidence:
            raise TypeError("History capture needs concrete coverage evidence")
        HistoryWindowEvidence.__post_init__(verdict)
        stream = requirement.stream
        if type(stream) is StateBufferStream:
            retained = state_buffer.records(stream.key)
            raw = tuple(CapturedHistoryRecord(record.fact, record.order) for record in retained)
        else:
            assert type(stream) is EventBufferStream
            retained_event = event_buffer.records(stream)
            raw = tuple(
                CapturedHistoryRecord(record.fact, record.candidate.order)
                for record in retained_event
            )
        prior: CapturedHistoryRecord | None = None
        selected: list[CapturedHistoryRecord] = []
        for record in raw:
            order = record.order
            if record.fact.when > barrier.when or order.cycle_id > barrier.cycle_id:
                raise ValueError("History buffer has a post-barrier record")
            if order.cycle_id == barrier.cycle_id and (
                record.fact.when != barrier.when or order.ordinal > barrier.max_append_ordinal
            ):
                raise ValueError("History buffer crossed the barrier ordinal")
            at_or_after, strictly_after = _age_in_window(
                record.fact.when, barrier.when, requirement.horizon.seconds
            )
            if type(stream) is EventBufferStream:
                if strictly_after:
                    selected.append(record)
            elif at_or_after:
                selected.append(record)
            else:
                prior = record
        if type(stream) is StateBufferStream and prior is not None:
            selected.insert(0, prior)
        complete = (
            verdict.retention_coverage == "complete"
            and verdict.observation_coverage.status == "complete"
        )
        if type(stream) is StateBufferStream and not any(
            not _age_in_window(record.fact.when, barrier.when, requirement.horizon.seconds)[1]
            for record in selected
        ):
            complete = False
        captures.append(
            CertifiedHistorySlice(requirement.requirement_id, tuple(selected), complete)
        )
    return freeze_history_view(barrier, declarations, tuple(captures))
