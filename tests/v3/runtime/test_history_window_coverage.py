"""Coverage of staged hot-history windows from explicit continuity evidence."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation_gaps import ObservationGap
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.frozen_history_capture import capture_frozen_history_view
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.history_window_coverage import (
    HistoryContinuityEvidence,
    certify_history_windows,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_acceptance import AcceptedStateTransition, AppendOrder
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer

START = datetime(2026, 10, 26, tzinfo=UTC)
ROOM = Location("room", room_id="kitchen")
STATE = StateBufferStream(state_identity_key("presence.room", ROOM))
EVENT = EventBufferStream("actuator.manual_control", ROOM)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "test")


def at(seconds: int):
    return format_instant(START + timedelta(seconds=seconds))


def setup(horizon: float = 10):
    producers = compose_fact_producers(
        type_claims=(FactTypeClaim("presence.room", "sensor", "state"),),
        state_claims=(StaticStateClaim("presence.room", ROOM, "sensor"),),
        event_declarations=(
            EventProducerDeclaration(
                "actuator.manual_control", ROOM, "layer0.manual_control_ingress"
            ),
        ),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )
    staged = stage_history_view_requirements(
        (
            HistoryViewRequirement("s", STATE, Window(horizon), "state_timeline"),
            HistoryViewRequirement("e", EVENT, Window(horizon), "event_occurrences"),
        ),
        producers=producers,
        retained_horizons={STATE: Window(max(900, horizon)), EVENT: Window(max(900, horizon))},
    )
    return (
        {"consumer": staged},
        StateTransitionBuffer({STATE.key: Window(900)}),
        EventOccurrenceBuffer({EVENT: Window(900)}),
    )


def continuity(*, since=0, process=(), stream=(), process_trust=True, stream_trust=True):
    return HistoryContinuityEvidence(
        observing_since=at(since),
        process_gaps=process,
        stream_gaps={STATE: stream, EVENT: stream},
        process_metadata_trustworthy=process_trust,
        stream_metadata_trustworthy={STATE: stream_trust, EVENT: stream_trust},
    )


def state(buffer, when: int, ordinal: int, *, available=True):
    fact = build_house_fact(
        fact_type="presence.room",
        value=True,
        where=ROOM,
        when=at(when),
        source=SOURCE,
        confidence=1 if available else None,
        available=available,
    ).fact
    buffer.append(AcceptedStateTransition(fact, AppendOrder(ordinal, 1)))
    return fact


def certify(declarations, state_buffer, event_buffer, evidence):
    return certify_history_windows(
        CycleInputBarrier(4, at(100), 1),
        declarations,
        evidence,
        state_buffer=state_buffer,
        event_buffer=event_buffer,
    )


def test_empty_event_is_complete_only_after_observation_start():
    declarations, state_buffer, event_buffer = setup()
    state(state_buffer, 85, 1)
    clean = certify(declarations, state_buffer, event_buffer, continuity())
    assert clean["e"].observation_coverage.status == "complete"
    view = capture_frozen_history_view(
        CycleInputBarrier(4, at(100), 1),
        declarations,
        clean,
        state_buffer=state_buffer,
        event_buffer=event_buffer,
    )
    assert view.reader_for("consumer").read("e") == ()
    late = certify(declarations, state_buffer, event_buffer, continuity(since=95))
    assert late["e"].observation_coverage.status == "incomplete"
    assert late["e"].observation_coverage.first_incomplete_at == format_instant(
        START + timedelta(seconds=90, microseconds=1)
    )


def test_state_requires_seed_and_unavailable_seed_marks_stream_gap():
    declarations, state_buffer, event_buffer = setup()
    verdict = certify(declarations, state_buffer, event_buffer, continuity())
    assert verdict["s"].retention_coverage == "truncated"
    state(state_buffer, 85, 1, available=False)
    verdict = certify(declarations, state_buffer, event_buffer, continuity())
    assert verdict["s"].retention_coverage == "complete"
    assert verdict["s"].observation_coverage.reasons == ("required_stream_unavailable",)
    state(state_buffer, 95, 2, available=True)
    verdict = certify(declarations, state_buffer, event_buffer, continuity())
    assert verdict["s"].observation_coverage.first_incomplete_at == at(90)


def test_scope_and_endpoint_gap_rules():
    declarations, state_buffer, event_buffer = setup()
    state(state_buffer, 85, 1)
    process = (ObservationGap(HistoryInterval(at(90), at(95), True, False), "clock_discontinuity"),)
    result = certify(declarations, state_buffer, event_buffer, continuity(process=process))
    assert result["s"].observation_coverage.first_incomplete_at == at(90)
    assert result["e"].observation_coverage.first_incomplete_at == format_instant(
        START + timedelta(seconds=90, microseconds=1)
    )
    stream = (
        ObservationGap(HistoryInterval(at(95), at(96), True, False), "required_stream_unavailable"),
    )
    result = certify(declarations, state_buffer, event_buffer, continuity(stream=stream))
    assert result["e"].observation_coverage.first_incomplete_at == at(95)


def test_gap_at_exact_left_boundary_affects_state_but_not_event():
    declarations, state_buffer, event_buffer = setup()
    state(state_buffer, 85, 1)
    point = (ObservationGap(HistoryInterval(at(90), at(90), True, True), "queue_overflow"),)
    result = certify(declarations, state_buffer, event_buffer, continuity(process=point))
    assert result["s"].observation_coverage.first_incomplete_at == at(90)
    assert result["e"].observation_coverage.status == "complete"


def test_stream_gap_is_scoped_to_its_exact_stream():
    declarations, state_buffer, event_buffer = setup()
    state(state_buffer, 85, 1)
    gap = ObservationGap(
        HistoryInterval(at(95), at(96), True, False), "required_stream_unavailable"
    )
    evidence = HistoryContinuityEvidence(
        at(0), (), {STATE: (gap,), EVENT: ()}, True, {STATE: True, EVENT: True}
    )
    result = certify(declarations, state_buffer, event_buffer, evidence)
    assert result["s"].observation_coverage.first_incomplete_at == at(95)
    assert result["e"].observation_coverage.status == "complete"


def test_stale_buffer_horizon_truncates_even_with_state_seed():
    declarations, _, _ = setup(horizon=901)
    state_buffer = StateTransitionBuffer({STATE.key: Window(900)})
    event_buffer = EventOccurrenceBuffer({EVENT: Window(900)})
    state(state_buffer, -900, 1)
    result = certify(declarations, state_buffer, event_buffer, continuity())
    assert result["s"].retention_coverage == "truncated"
    assert result["e"].retention_coverage == "truncated"


def test_unknown_metadata_never_certifies_empty_event():
    declarations, state_buffer, event_buffer = setup()
    for evidence in (continuity(process_trust=False), continuity(stream_trust=False)):
        result = certify(declarations, state_buffer, event_buffer, evidence)
        assert result["e"].observation_coverage.reasons == ("continuity_metadata_unknown",)
        assert result["e"].observation_coverage.first_incomplete_at == at(90)


@settings(max_examples=15, derandomize=True)
@given(st.integers(min_value=91, max_value=99))
def test_gap_inside_window_always_invalidates_even_with_no_events(second):
    declarations, state_buffer, event_buffer = setup()
    gap = ObservationGap(HistoryInterval(at(second), at(second + 1), True, False), "queue_overflow")
    result = certify(declarations, state_buffer, event_buffer, continuity(process=(gap,)))
    assert result["e"].observation_coverage.status == "incomplete"


def test_missing_stream_evidence_or_future_observation_rejects():
    declarations, state_buffer, event_buffer = setup()
    bad = HistoryContinuityEvidence(at(0), (), {STATE: ()}, True, {STATE: True})
    with pytest.raises(ValueError, match="exact stream"):
        certify(declarations, state_buffer, event_buffer, bad)
    with pytest.raises(ValueError, match="after barrier"):
        certify(declarations, state_buffer, event_buffer, continuity(since=101))
