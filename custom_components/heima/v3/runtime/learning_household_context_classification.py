"""Classify a Layer-3 learner's household-context censoring scope."""

from typing import Literal

from .learning_fact_slot import FactSlot

type LearningContextKind = Literal["behavior", "physical"]

_PERSON_RELATED_EXACT = frozenset(
    {
        "occupancy",
        "occupancy.physical",
        "presence",
        "presence.household",
        "occupied_without_residents",
        "actuator.manual_control",
        "actuator.correction",
        "reaction.advisory_feedback",
    }
)
_PERSON_RELATED_PREFIXES = ("occupancy.evidence.", "activity.", "household.")


def _person_related(fact_type: str) -> bool:
    return fact_type in _PERSON_RELATED_EXACT or fact_type.startswith(_PERSON_RELATED_PREFIXES)


def classify_learning_context(
    *,
    feature_slots: tuple[FactSlot, ...] = (),
    outcome_slots: tuple[FactSlot, ...] = (),
    episode_member_slots: tuple[FactSlot, ...] = (),
    anchor_slot: FactSlot | None = None,
) -> LearningContextKind:
    """Derive behavior/physical from read inputs; an anchor alone is excluded."""
    for slots in (feature_slots, outcome_slots, episode_member_slots):
        if type(slots) is not tuple:
            raise TypeError("Learning context source inventory must be a tuple")
        for slot in slots:
            if type(slot) is not FactSlot:
                raise TypeError("Learning context source must be a FactSlot")
            FactSlot.__post_init__(slot)
    if anchor_slot is not None:
        if type(anchor_slot) is not FactSlot:
            raise TypeError("Learning context anchor must be a FactSlot")
        FactSlot.__post_init__(anchor_slot)
    if any(
        _person_related(slot.fact_type)
        for slots in (feature_slots, outcome_slots, episode_member_slots)
        for slot in slots
    ):
        return "behavior"
    return "physical"
