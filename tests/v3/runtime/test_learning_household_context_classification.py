"""Layer-3 behavior versus physical household-context classification."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_household_context_classification import (
    classify_learning_context,
)

HOUSE = Location("casa")
ROOM = Location("room", room_id="kitchen")


def _slot(fact_type, where=HOUSE):
    return FactSlot(fact_type, where)


@pytest.mark.parametrize(
    "fact_type",
    [
        "occupancy",
        "occupancy.physical",
        "occupancy.evidence.motion",
        "presence",
        "presence.household",
        "occupied_without_residents",
        "activity.cooking",
        "actuator.manual_control",
        "actuator.correction",
        "reaction.advisory_feedback",
        "household.guest_stay",
        "household.planned_absence",
    ],
)
def test_person_related_feature_classifies_behavior(fact_type):
    assert classify_learning_context(feature_slots=(_slot(fact_type, ROOM),)) == "behavior"


def test_outcome_and_episode_members_count_but_anchor_does_not():
    anchor = _slot("occupancy.departure")
    physical = _slot("temperature.indoor", ROOM)
    assert classify_learning_context(feature_slots=(physical,), anchor_slot=anchor) == "physical"
    assert (
        classify_learning_context(feature_slots=(physical,), anchor_slot=_slot("presence"))
        == "physical"
    )
    assert classify_learning_context(outcome_slots=(_slot("presence.household"),)) == "behavior"
    assert classify_learning_context(episode_member_slots=(_slot("activity.sleep"),)) == "behavior"


@pytest.mark.parametrize(
    "fact_type",
    ["temperature.indoor", "occupancy.departure", "occupancy.evidence", "house", "activity"],
)
def test_unlisted_input_is_physical(fact_type):
    assert classify_learning_context(feature_slots=(_slot(fact_type),)) == "physical"


def test_empty_inputs_are_physical_and_invalid_inventory_rejects():
    assert classify_learning_context() == "physical"
    with pytest.raises(TypeError, match="tuple"):
        classify_learning_context(feature_slots=[_slot("presence")])
    with pytest.raises(TypeError, match="FactSlot"):
        classify_learning_context(feature_slots=("presence",))


@settings(max_examples=30)
@given(
    st.lists(st.sampled_from(["temperature.indoor", "room.humidity", "energy.power"]), max_size=8)
)
def test_property_physical_inputs_stay_physical(fact_types):
    assert (
        classify_learning_context(feature_slots=tuple(_slot(value) for value in fact_types))
        == "physical"
    )
