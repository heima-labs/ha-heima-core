"""Exact state transition anchor source and immutable value filters."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_state_transition_anchor_staging import (
    StagedStateTransitionAnchor,
    StateTransitionAnchor,
    stage_state_transition_anchor,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("room.mode", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _producers():
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("room.mode", "sensor.mode", "state"),
            FactTypeClaim("motion.episode", "motion.event", "event"),
        ),
        state_claims=(StaticStateClaim("room.mode", ROOM, "sensor.mode"),),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


def _stage(anchor):
    return stage_state_transition_anchor(
        anchor,
        _producers(),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


def test_none_filters_mean_any_available_previous_and_new_value():
    anchor = StateTransitionAnchor(STATE)
    staged = _stage(anchor)
    assert staged.source.source == STATE
    assert staged.source.owner_id == "sensor.mode"
    assert staged.from_values is None and staged.to_values is None


def test_value_filters_are_copied_to_immutable_evidence_values():
    from_value = {"kind": ["away"]}
    anchor = StateTransitionAnchor(STATE, (from_value,), ("home", True, 3))
    staged = _stage(anchor)
    from_value["kind"].append("mutated")
    assert staged.from_values[0]["kind"] == ("away",)
    assert staged.to_values == ("home", True, 3)
    with pytest.raises(TypeError):
        staged.from_values[0]["kind"] = ("bad",)


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (EVENT, "kind"),
        (FactSlot("room.mode", Location("casa")), "exact state"),
        (FactSlot("unknown.mode", ROOM), "no producer"),
    ],
)
def test_anchor_rejects_wrong_source(source, message):
    with pytest.raises(ValueError, match=message):
        _stage(StateTransitionAnchor(source))


@pytest.mark.parametrize("bad", [["home"], "home", (object(),), ({"bad": object()},)])
def test_filter_must_be_tuple_of_evidence_values(bad):
    with pytest.raises((TypeError, ValueError), match="filter|value"):
        _stage(StateTransitionAnchor(STATE, bad))


def test_direct_staged_result_and_wrong_declaration_reject():
    with pytest.raises(TypeError, match="StateTransitionAnchor"):
        _stage(STATE)
    with pytest.raises(TypeError, match="Stage a state transition anchor"):
        StagedStateTransitionAnchor(StateTransitionAnchor(STATE), None, None, None)


@settings(max_examples=30)
@given(st.lists(st.integers(min_value=-(2**53 - 1), max_value=2**53 - 1), max_size=5))
def test_property_primitive_filter_order_is_preserved(values):
    staged = _stage(StateTransitionAnchor(STATE, tuple(values)))
    assert staged.from_values == tuple(values)
