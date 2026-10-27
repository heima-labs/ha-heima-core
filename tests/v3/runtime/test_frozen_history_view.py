"""Layer 0 §4.1 frozen, scoped history projection from certified captures."""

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
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.frozen_history_view import (
    CapturedHistoryRecord,
    CertifiedHistorySlice,
    freeze_history_view,
)
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

ROOM = Location("room", room_id="kitchen")
OTHER = Location("room", room_id="hall")
START = datetime(2026, 10, 20, tzinfo=UTC)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "test")
STATE = StateBufferStream(state_identity_key("presence.room", ROOM))
EVENT = EventBufferStream("actuator.manual_control", ROOM)


def at(second: int):
    return format_instant(START + timedelta(seconds=second))


def fact(second: int, event: bool = False, where: Location = ROOM):
    return build_house_fact(
        fact_type="actuator.manual_control" if event else "presence.room",
        value=True,
        where=where,
        when=at(second),
        source=SOURCE,
        confidence=1,
    ).fact


def record(
    second: int, *, event: bool = False, ordinal: int = 1, cycle: int = 1, where: Location = ROOM
):
    return CapturedHistoryRecord(fact(second, event, where), AppendOrder(cycle, ordinal))


def requirements():
    producers = compose_fact_producers(
        type_claims=(FactTypeClaim("presence.room", "sensor", "state"),),
        state_claims=(StaticStateClaim("presence.room", ROOM, "sensor"),),
        event_declarations=(
            EventProducerDeclaration(
                "actuator.manual_control", ROOM, "layer0.manual_control_ingress"
            ),
        ),
        room_ids=frozenset({"kitchen"}),
        zone_ids=frozenset(),
    )
    return stage_history_view_requirements(
        (
            HistoryViewRequirement("state", STATE, Window(10), "state_timeline"),
            HistoryViewRequirement("event", EVENT, Window(10), "event_occurrences"),
        ),
        producers=producers,
        retained_horizons={STATE: Window(10), EVENT: Window(10)},
    )


def freeze(state, event, barrier=None):
    state_requirement, event_requirement = requirements()
    return freeze_history_view(
        CycleInputBarrier(2, at(10), 1) if barrier is None else barrier,
        {"layer3": (state_requirement,), "layer5": (event_requirement,)},
        (state, event),
    )


def state_capture(records=(), complete=True):
    return CertifiedHistorySlice("state", records, complete)


def event_capture(records=(), complete=True):
    return CertifiedHistorySlice("event", records, complete)


def test_scoped_immutable_barrier_snapshot_and_empty_event_interval():
    state = state_capture((record(0), record(10, cycle=2)), True)
    view = freeze(state, event_capture())
    assert view.reader_for("layer3").read("state") == tuple(r.fact for r in state.records)
    assert view.reader_for("layer5").read("event") == ()
    with pytest.raises(ValueError, match="not declared"):
        view.reader_for("layer3").read("event")
    with pytest.raises(ValueError, match="no declared"):
        view.reader_for("unknown")
    with pytest.raises(TypeError):
        view.reader_for("layer3")._slices["state"] = ()


def test_direct_capture_accepts_interior_current_cycle_instant():
    state = state_capture((record(0), record(9, cycle=2)), True)
    event = event_capture((record(9, event=True, cycle=2),), True)
    view = freeze(state, event)
    assert view.reader_for("layer3").read("state") == tuple(r.fact for r in state.records)
    assert view.reader_for("layer5").read("event") == tuple(r.fact for r in event.records)


def test_incomplete_coverage_is_none_even_if_records_exist():
    assert (
        freeze(state_capture((record(0),), False), event_capture((), False))
        .reader_for("layer3")
        .read("state")
        is None
    )
    assert (
        freeze(state_capture((record(0),), False), event_capture((), False))
        .reader_for("layer5")
        .read("event")
        is None
    )


@pytest.mark.parametrize("records", [(), (record(1),), (record(10, cycle=2),)])
def test_complete_state_requires_predecessor_at_or_before_window_start(records):
    with pytest.raises(ValueError, match="at-or-before-start"):
        freeze(state_capture(records), event_capture())


@pytest.mark.parametrize(
    "bad",
    [
        record(11, cycle=3),
        record(10, cycle=2, ordinal=2),
        record(0, where=OTHER),
    ],
)
def test_state_capture_rejects_future_ordinal_and_wrong_stream(bad):
    with pytest.raises(ValueError):
        freeze(state_capture((record(0), bad)), event_capture())


def test_event_window_boundary_and_older_event():
    view = freeze(state_capture((record(0),)), event_capture((record(1, event=True),)))
    assert view.reader_for("layer5").read("event") == (fact(1, True),)
    with pytest.raises(ValueError, match="open-start"):
        freeze(state_capture((record(0),)), event_capture((record(0, event=True),)))
    with pytest.raises(ValueError, match="open-start"):
        freeze(state_capture((record(0),)), event_capture((record(-1, event=True),)))


def test_missing_extra_duplicate_and_cross_consumer_requirement_rejected():
    staged = requirements()
    barrier = CycleInputBarrier(2, at(10), 1)
    with pytest.raises(ValueError, match="needs a capture"):
        freeze_history_view(barrier, {"x": staged}, (state_capture((record(0),)),))
    with pytest.raises(ValueError, match="not declared"):
        freeze_history_view(barrier, {"x": ()}, (event_capture(),))
    with pytest.raises(ValueError, match="repeats"):
        freeze_history_view(
            barrier, {"x": staged}, (state_capture((record(0),)), event_capture(), event_capture())
        )
    with pytest.raises(ValueError, match="unique"):
        freeze_history_view(
            barrier, {"x": (staged[0],), "y": (staged[0],)}, (state_capture((record(0),)),)
        )


@given(st.integers(min_value=1, max_value=9))
@settings(max_examples=20, derandomize=True)
def test_state_predecessor_property(offset):
    with pytest.raises(ValueError, match="at-or-before-start"):
        freeze(state_capture((record(offset),)), event_capture())
    assert (
        freeze(state_capture((record(0), record(offset, ordinal=2))), event_capture())
        .reader_for("layer3")
        .read("state")
        is not None
    )


def test_capture_rejects_regressing_fact_instants_even_with_increasing_ordinals():
    with pytest.raises(ValueError, match="regress"):
        freeze(
            state_capture((record(0), record(-1, ordinal=2))),
            event_capture(),
        )


def test_complete_state_rejects_extra_predecessor_before_window_start():
    with pytest.raises(ValueError, match="extra predecessors"):
        freeze(state_capture((record(-2), record(-1, ordinal=2))), event_capture())


def test_state_keeps_multiple_transitions_exactly_at_window_start():
    view = freeze(state_capture((record(0), record(0, ordinal=2))), event_capture())
    assert len(view.reader_for("layer3").read("state")) == 2
