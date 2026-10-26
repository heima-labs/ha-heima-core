"""The active Layer-0 cycle owns one certified frozen history view."""

from datetime import timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation_gaps import ObservationGap
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.history_window_coverage import HistoryContinuityEvidence
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer
from tests.v3.runtime.test_cycle_runner import ANCHOR, setup

ROOM = Location("room", room_id="kitchen")
EVENT = EventBufferStream("actuator.manual_control", ROOM)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "test")


def declarations():
    producers = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(
            EventProducerDeclaration(
                "actuator.manual_control", ROOM, "layer0.manual_control_ingress"
            ),
        ),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )
    staged = stage_history_view_requirements(
        (HistoryViewRequirement("events", EVENT, Window(10), "event_occurrences"),),
        producers=producers,
        retained_horizons={EVENT: Window(900)},
    )
    return {"learner": staged}


def continuity(*, trustworthy=True, gaps=()):
    return HistoryContinuityEvidence(
        format_instant(ANCHOR - timedelta(seconds=900)),
        gaps,
        {EVENT: ()},
        trustworthy,
        {EVENT: True},
    )


def buffers():
    return StateTransitionBuffer({}), EventOccurrenceBuffer({EVENT: Window(900)})


def append_event(states, lease, buffer):
    fact = build_house_fact(
        fact_type="actuator.manual_control",
        value=True,
        where=ROOM,
        when=lease.tick.when,
        source=SOURCE,
        confidence=1,
    ).fact
    order = states.allocate_order(lease.state)
    buffer.append(prepare_pending_fact(fact, order, "event"))
    return fact


def test_requires_active_captured_barrier_before_reading_continuity():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    state_buffer, event_buffer = buffers()
    calls = []

    def read():
        calls.append(True)
        return continuity()

    lease = runner.begin("history")
    with pytest.raises(RuntimeError, match="captured intake barrier"):
        runner.frozen_history_view(lease, declarations(), read, state_buffer, event_buffer)
    assert calls == []
    barrier = runner.capture_after_intake(lease)
    view = runner.frozen_history_view(lease, declarations(), read, state_buffer, event_buffer)
    assert view.barrier is barrier
    assert view.reader_for("learner").read("events") == ()
    assert calls == [True]


def test_declaration_and_continuity_ports_are_independently_required():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("history")
    runner.capture_after_intake(lease)
    state_buffer, event_buffer = buffers()
    with pytest.raises(TypeError, match="declarations and a continuity reader"):
        runner.frozen_history_view(lease, None, continuity, state_buffer, event_buffer)
    with pytest.raises(TypeError, match="declarations and a continuity reader"):
        runner.frozen_history_view(lease, declarations(), None, state_buffer, event_buffer)
    assert (
        runner.frozen_history_view(lease, declarations(), continuity, state_buffer, event_buffer)
        .reader_for("learner")
        .read("events")
        == ()
    )


def test_retry_keeps_original_view_after_later_append_and_changed_declaration_rejects():
    runner, states, _previous, _port, _active, _comparisons = setup()
    state_buffer, event_buffer = buffers()
    lease = runner.begin("history")
    runner.capture_after_intake(lease)
    reads = []

    def read():
        reads.append(True)
        return continuity()

    staged = declarations()
    view = runner.frozen_history_view(lease, staged, read, state_buffer, event_buffer)
    append_event(states, lease, event_buffer)
    assert runner.frozen_history_view(lease, dict(staged), read, state_buffer, event_buffer) is view
    assert reads == [True]
    with pytest.raises(ValueError, match="changed"):
        runner.frozen_history_view(lease, {}, read, state_buffer, event_buffer)


def test_gap_and_unknown_metadata_freeze_incomplete_event():
    for evidence in (
        continuity(trustworthy=False),
        continuity(
            gaps=(
                ObservationGap(
                    HistoryInterval(
                        format_instant(ANCHOR - timedelta(seconds=5)),
                        format_instant(ANCHOR - timedelta(seconds=4)),
                        True,
                        False,
                    ),
                    "process_interruption",
                ),
            )
        ),
    ):
        runner, _states, _previous, _port, _active, _comparisons = setup()
        lease = runner.begin("history")
        runner.capture_after_intake(lease)
        state_buffer, event_buffer = buffers()
        view = runner.frozen_history_view(
            lease, declarations(), lambda: evidence, state_buffer, event_buffer
        )
        assert view.reader_for("learner").read("events") is None


def test_failed_or_reentrant_continuity_read_cannot_publish_view():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("history")
    runner.capture_after_intake(lease)
    state_buffer, event_buffer = buffers()

    def fail():
        raise RuntimeError("metadata unavailable")

    with pytest.raises(RuntimeError, match="metadata unavailable"):
        runner.frozen_history_view(lease, declarations(), fail, state_buffer, event_buffer)
    view = runner.frozen_history_view(lease, declarations(), continuity, state_buffer, event_buffer)
    assert view.reader_for("learner").read("events") == ()


def test_continuity_port_cannot_change_declarations_or_end_lease_mid_capture():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("history")
    runner.capture_after_intake(lease)
    state_buffer, event_buffer = buffers()
    staged = declarations()

    def replace_declarations():
        staged.clear()
        return continuity()

    with pytest.raises(RuntimeError, match="declarations changed"):
        runner.frozen_history_view(lease, staged, replace_declarations, state_buffer, event_buffer)
    staged = declarations()

    def end_lease():
        runner.abort(lease)
        return continuity()

    with pytest.raises(RuntimeError, match="no longer active"):
        runner.frozen_history_view(lease, staged, end_lease, state_buffer, event_buffer)


def test_completed_cycle_releases_frozen_view_and_stale_lease():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    state_buffer, event_buffer = buffers()
    first = runner.begin("first")
    runner.capture_after_intake(first)
    first_view = runner.frozen_history_view(
        first, declarations(), continuity, state_buffer, event_buffer
    )
    runner.complete(first, ())
    with pytest.raises(RuntimeError, match="no longer active"):
        runner.frozen_history_view(first, declarations(), continuity, state_buffer, event_buffer)
    second = runner.begin("second")
    runner.capture_after_intake(second)
    second_view = runner.frozen_history_view(
        second, declarations(), continuity, state_buffer, event_buffer
    )
    assert second_view is not first_view
    assert second_view.barrier.cycle_id > first_view.barrier.cycle_id


@given(st.integers(min_value=0, max_value=5))
@settings(max_examples=6, derandomize=True)
def test_generated_intake_events_are_frozen_once(count):
    runner, states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("history")
    state_buffer, event_buffer = buffers()
    expected = tuple(append_event(states, lease, event_buffer) for _ in range(count))
    runner.capture_after_intake(lease)
    staged = declarations()
    view = runner.frozen_history_view(lease, staged, continuity, state_buffer, event_buffer)
    assert view.reader_for("learner").read("events") == expected
    assert runner.frozen_history_view(lease, staged, continuity, state_buffer, event_buffer) is view
