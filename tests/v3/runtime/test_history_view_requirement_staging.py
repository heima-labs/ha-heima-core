"""Layer 0 §4.1 staging of declared current-cycle history reads."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    StagedHistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = StateBufferStream(state_identity_key("presence.room", ROOM))
EVENT = EventBufferStream("actuator.manual_control", ROOM)


def inventory():
    return compose_fact_producers(
        type_claims=(FactTypeClaim("presence.room", "layer2.sensor", "state"),),
        state_claims=(StaticStateClaim("presence.room", ROOM, "layer2.sensor"),),
        event_declarations=(
            EventProducerDeclaration(
                "actuator.manual_control", ROOM, "layer0.manual_control_ingress"
            ),
        ),
        room_ids=frozenset({"kitchen"}),
        zone_ids=frozenset(),
    )


def stage(requirements, horizons=None):
    return stage_history_view_requirements(
        requirements,
        producers=inventory(),
        retained_horizons={STATE: Window(900), EVENT: Window(3600)}
        if horizons is None
        else horizons,
    )


def test_accepts_exact_state_and_event_streams_at_retention_boundary():
    result = stage(
        (
            HistoryViewRequirement("s", STATE, Window(900), "state_timeline"),
            HistoryViewRequirement("e", EVENT, Window(3600), "event_occurrences"),
        )
    )
    assert tuple(item.requirement.requirement_id for item in result) == ("s", "e")
    assert tuple(item.owner_id for item in result) == (
        "layer2.sensor",
        "layer0.manual_control_ingress",
    )


@pytest.mark.parametrize("stream,kind", [(STATE, "event_occurrences"), (EVENT, "state_timeline")])
def test_rejects_mismatched_slice_kind(stream, kind):
    with pytest.raises(ValueError, match="slice kind"):
        stage((HistoryViewRequirement("x", stream, Window(1), kind),))


@pytest.mark.parametrize(
    "stream",
    [
        StateBufferStream(state_identity_key("presence.room", Location("room", room_id="other"))),
        EventBufferStream("actuator.manual_control", Location("room", room_id="other")),
    ],
)
def test_rejects_unregistered_exact_stream(stream):
    with pytest.raises(ValueError, match="registered"):
        stage(
            (
                HistoryViewRequirement(
                    "x",
                    stream,
                    Window(1),
                    "state_timeline" if type(stream) is StateBufferStream else "event_occurrences",
                ),
            )
        )


@pytest.mark.parametrize("value", [899.999999, 900.000001])
def test_retained_horizon_boundary(value):
    requirement = HistoryViewRequirement("x", STATE, Window(value), "state_timeline")
    if value <= 900:
        assert len(stage((requirement,))) == 1
    else:
        with pytest.raises(ValueError, match="retained horizon"):
            stage((requirement,))


def test_missing_retained_stream_and_duplicate_ids_rejected():
    requirement = HistoryViewRequirement("x", EVENT, Window(1), "event_occurrences")
    with pytest.raises(ValueError, match="retained horizon"):
        stage((requirement,), {})
    with pytest.raises(ValueError, match="Duplicate"):
        stage((requirement, requirement))


@pytest.mark.parametrize("identifier", ["", 42, False])
def test_nonempty_primitive_requirement_id(identifier):
    with pytest.raises((TypeError, ValueError)):
        stage((HistoryViewRequirement(identifier, STATE, Window(1), "state_timeline"),))


@given(st.floats(min_value=0.001, max_value=7200, allow_nan=False, allow_infinity=False))
@settings(max_examples=80, derandomize=True)
def test_retention_monotonicity_property(seconds):
    requirement = HistoryViewRequirement("p", EVENT, Window(seconds), "event_occurrences")
    for retained in (seconds, seconds + 1):
        assert len(stage((requirement,), {EVENT: Window(retained)})) == 1
    if seconds > 0.001:
        with pytest.raises(ValueError, match="retained horizon"):
            stage((requirement,), {EVENT: Window(seconds / 2)})


def test_empty_union_is_valid_and_wrong_requirement_shape_is_rejected():
    assert stage(()) == ()
    with pytest.raises(TypeError, match="concrete requirements"):
        stage(("not-a-requirement",))


@pytest.mark.parametrize("kind", ["unknown", None])
def test_slice_kind_closed_vocabulary(kind):
    with pytest.raises(ValueError, match="slice kind"):
        HistoryViewRequirement("x", STATE, Window(1), kind)


def test_non_window_horizon_rejected_even_if_numeric_value_is_positive():
    with pytest.raises(TypeError, match="positive Window"):
        HistoryViewRequirement("x", STATE, 1, "state_timeline")


def test_noncanonical_id_and_direct_staged_result_rejected():
    with pytest.raises((ValueError, UnicodeError)):
        HistoryViewRequirement("\ud800", STATE, Window(1), "state_timeline")
    requirement = HistoryViewRequirement("x", STATE, Window(1), "state_timeline")
    with pytest.raises(TypeError, match="Stage a history requirement"):
        StagedHistoryViewRequirement(requirement, "layer2.sensor")
