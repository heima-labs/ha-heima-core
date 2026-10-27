"""Capture exact short-term buffer windows into a scoped frozen view."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.frozen_history_capture import (
    HistoryWindowEvidence,
    capture_frozen_history_view,
)
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_acceptance import AcceptedStateTransition, AppendOrder
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer

ROOM = Location("room", room_id="kitchen")
STATE = StateBufferStream(state_identity_key("presence.room", ROOM))
EVENT = EventBufferStream("actuator.manual_control", ROOM)
START = datetime(2026, 10, 26, tzinfo=UTC)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "test")
COMPLETE = HistoryWindowEvidence("complete", ObservationCoverage("complete", (), None))


def at(seconds):
    return format_instant(START + timedelta(seconds=seconds))


def _fact(seconds, *, event=False):
    return build_house_fact(
        fact_type="actuator.manual_control" if event else "presence.room",
        value=True,
        where=ROOM,
        when=at(seconds),
        source=SOURCE,
        confidence=1,
    ).fact


def _setup(*, horizon=10):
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
        retained_horizons={STATE: Window(900), EVENT: Window(900)},
    )
    return (
        {"consumer": staged},
        StateTransitionBuffer({STATE.key: Window(900)}),
        EventOccurrenceBuffer({EVENT: Window(900)}),
    )


def _state(buffer, seconds, cycle, ordinal=1):
    fact = _fact(seconds)
    buffer.append(AcceptedStateTransition(fact, AppendOrder(cycle, ordinal)))
    return fact


def _event(buffer, seconds, cycle, ordinal=1):
    fact = _fact(seconds, event=True)
    buffer.append(prepare_pending_fact(fact, AppendOrder(cycle, ordinal), "event"))
    return fact


def _capture(declarations, state, event, *, coverage=None, barrier=None):
    return capture_frozen_history_view(
        CycleInputBarrier(4, at(100), 2) if barrier is None else barrier,
        declarations,
        {"s": COMPLETE, "e": COMPLETE} if coverage is None else coverage,
        state_buffer=state,
        event_buffer=event,
    )


def test_captures_latest_state_predecessor_and_open_start_events():
    declarations, state, event = _setup()
    _state(state, 80, 1)
    prior = _state(state, 85, 2)
    at_start = _state(state, 90, 3)
    _event(event, 90, 1)
    inside = _event(event, 91, 2)
    at_end = _event(event, 100, 4)
    view = _capture(declarations, state, event)
    reader = view.reader_for("consumer")
    assert reader.read("s") == (prior, at_start)
    assert reader.read("e") == (inside, at_end)


def test_empty_event_is_complete_but_unseeded_state_is_missing():
    declarations, state, event = _setup()
    view = _capture(declarations, state, event)
    assert view.reader_for("consumer").read("s") is None
    assert view.reader_for("consumer").read("e") == ()


def test_state_at_closed_start_seeds_complete_window():
    declarations, state, event = _setup()
    at_start = _state(state, 90, 1)
    assert _capture(declarations, state, event).reader_for("consumer").read("s") == (at_start,)


def test_current_cycle_interior_instants_are_visible_at_later_barrier():
    declarations, state, event = _setup()
    predecessor = _state(state, 90, 3)
    interior_state = _state(state, 99, 4, ordinal=1)
    interior_event = _event(event, 99, 4, ordinal=2)
    view = _capture(declarations, state, event)
    reader = view.reader_for("consumer")
    assert reader.read("s") == (predecessor, interior_state)
    assert reader.read("e") == (interior_event,)


@settings(max_examples=9, derandomize=True)
@given(st.integers(min_value=91, max_value=99))
def test_property_current_cycle_interior_instant_survives_capture(second):
    declarations, state, event = _setup()
    _state(state, 90, 3)
    interior = _event(event, second, 4, ordinal=1)
    assert _capture(declarations, state, event).reader_for("consumer").read("e") == (interior,)


def test_coverage_or_retention_break_yields_none_without_zero_event():
    declarations, state, event = _setup()
    _state(state, 85, 1)
    incomplete = HistoryWindowEvidence(
        "complete", ObservationCoverage("incomplete", ("process_interruption",), at(95))
    )
    view = _capture(
        declarations,
        state,
        event,
        coverage={"s": COMPLETE, "e": incomplete},
    )
    assert view.reader_for("consumer").read("s") is not None
    assert view.reader_for("consumer").read("e") is None
    truncated = HistoryWindowEvidence("truncated", ObservationCoverage("complete", (), None))
    view = _capture(declarations, state, event, coverage={"s": truncated, "e": COMPLETE})
    assert view.reader_for("consumer").read("s") is None


def test_post_barrier_record_and_missing_evidence_reject():
    declarations, state, event = _setup()
    _state(state, 101, 4)
    with pytest.raises(ValueError, match="post-barrier"):
        _capture(declarations, state, event)
    declarations, state, event = _setup()
    _event(event, 100, 4, ordinal=3)
    with pytest.raises(ValueError, match="barrier ordinal"):
        _capture(declarations, state, event)
    with pytest.raises(ValueError, match="exact coverage evidence"):
        _capture(
            declarations,
            StateTransitionBuffer({STATE.key: Window(900)}),
            event,
            coverage={"s": COMPLETE},
        )


@settings(max_examples=20, derandomize=True)
@given(st.integers(min_value=1, max_value=88))
def test_generated_old_state_history_keeps_only_latest_predecessor(prior_second):
    declarations, state, event = _setup()
    _state(state, prior_second, 1)
    latest = _state(state, 89, 2)
    assert _capture(declarations, state, event).reader_for("consumer").read("s") == (latest,)
