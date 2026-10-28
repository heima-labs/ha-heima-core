"""Exact event sources are mandatory before Layer-3 event reads are staged."""

from enum import StrEnum

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_event_occurrence_anchor_staging import (
    EventOccurrenceAnchor,
    StagedEventOccurrenceAnchor,
    stage_event_occurrence_anchor,
)
from custom_components.heima.v3.runtime.learning_event_window_outcome_staging import (
    EventWindowOutcome,
    StagedEventWindowOutcome,
    stage_event_window_outcome,
)
from custom_components.heima.v3.runtime.learning_fact_slot import (
    FactSlot,
    ResolvedFactSlot,
    resolve_event_fact_slot,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

KITCHEN = Location("room", room_id="kitchen")
BEDROOM = Location("room", room_id="bedroom")
EVENT_SLOT = FactSlot("motion.episode", KITCHEN)


def inventory(*, declared=True):
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("motion.episode", "semantic.motion", "event"),
            FactTypeClaim("temperature.indoor", "sensor.temp", "state"),
        ),
        state_claims=(StaticStateClaim("temperature.indoor", KITCHEN, "sensor.temp"),),
        event_declarations=(
            (EventProducerDeclaration("motion.episode", KITCHEN, "semantic.motion"),)
            if declared
            else ()
        ),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )


def resolve(slot, *, declared=True):
    return resolve_event_fact_slot(
        slot,
        inventory(declared=declared),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )


def test_exact_event_source_resolves_to_declaring_owner():
    resolved = resolve(EVENT_SLOT)
    assert resolved.owner_id == "semantic.motion"
    assert resolved.emission_kind == "event"


@pytest.mark.parametrize(
    ("slot", "message"),
    [
        (FactSlot("motion.episode", BEDROOM), "exact event producer"),
        (FactSlot("motion.episode", Location("casa")), "exact event producer"),
        (FactSlot("temperature.indoor", KITCHEN), "kind"),
        (FactSlot("unknown.episode", KITCHEN), "no producer"),
        (FactSlot("motion.episode", Location("room", room_id="garage")), "unknown room"),
    ],
)
def test_event_source_rejects_wrong_location_kind_or_missing_claim(slot, message):
    with pytest.raises(ValueError, match=message):
        resolve(slot)


def test_event_type_claim_without_exact_declaration_is_not_a_source():
    with pytest.raises(ValueError, match="exact event producer"):
        resolve(EVENT_SLOT, declared=False)


def test_resolved_event_source_cannot_be_fabricated():
    with pytest.raises(TypeError, match="Resolve a .*FactSlot"):
        ResolvedFactSlot(EVENT_SLOT, "semantic.motion")


def test_event_anchor_stages_exact_source_and_frozen_filter():
    mutable_value = {"direction": "enter"}
    staged = stage_event_occurrence_anchor(
        EventOccurrenceAnchor(EVENT_SLOT, (mutable_value,)),
        inventory(),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )
    assert staged.source.owner_id == "semantic.motion"
    assert staged.values == ({"direction": "enter"},)
    mutable_value["direction"] = "leave"
    assert staged.values == ({"direction": "enter"},)
    with pytest.raises(TypeError, match="Stage an event occurrence"):
        StagedEventOccurrenceAnchor(EventOccurrenceAnchor(EVENT_SLOT), staged.source, None)


@pytest.mark.parametrize("values", [[], ["enter"], (object(),), (float("nan"),)])
def test_event_anchor_rejects_mutable_or_invalid_filters(values):
    with pytest.raises((TypeError, ValueError)):
        stage_event_occurrence_anchor(
            EventOccurrenceAnchor(EVENT_SLOT, values),
            inventory(),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


def test_event_anchor_rejects_type_claim_without_exact_event_declaration():
    with pytest.raises(ValueError, match="exact event producer"):
        stage_event_occurrence_anchor(
            EventOccurrenceAnchor(EVENT_SLOT),
            inventory(declared=False),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


@pytest.mark.parametrize("result", ["occurred", "count"])
def test_event_window_outcome_stages_exact_source_and_result(result):
    outcome = EventWindowOutcome(EVENT_SLOT, Window(60), result)
    staged = stage_event_window_outcome(
        outcome,
        inventory(),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )
    assert staged.source.owner_id == "semantic.motion"
    assert staged.result == result
    with pytest.raises(TypeError, match="Stage an event window"):
        StagedEventWindowOutcome(outcome, staged.source, result)


@pytest.mark.parametrize("result", ["", "average", 1, True])
def test_event_window_outcome_rejects_unsupported_result(result):
    with pytest.raises((TypeError, ValueError)):
        stage_event_window_outcome(
            EventWindowOutcome(EVENT_SLOT, Window(60), result),
            inventory(),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


def test_event_window_result_requires_primitive_string_even_when_equal_to_supported_value():
    class Alias(StrEnum):
        OCCURRED = "occurred"

    with pytest.raises(ValueError, match="occurred or count"):
        stage_event_window_outcome(
            EventWindowOutcome(EVENT_SLOT, Window(60), Alias.OCCURRED),
            inventory(),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


def test_event_window_outcome_rejects_type_claim_without_exact_declaration():
    with pytest.raises(ValueError, match="exact event producer"):
        stage_event_window_outcome(
            EventWindowOutcome(EVENT_SLOT, Window(60), "occurred"),
            inventory(declared=False),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


def test_event_window_outcome_revalidates_forged_nonpositive_window():
    forged_window = object.__new__(Window)
    object.__setattr__(forged_window, "seconds", 0.0)
    with pytest.raises(ValueError, match="positive"):
        stage_event_window_outcome(
            EventWindowOutcome(EVENT_SLOT, forged_window, "count"),
            inventory(),
            room_ids=frozenset({"kitchen", "bedroom"}),
            zone_ids=frozenset(),
        )


@given(st.integers(min_value=1, max_value=86_400))
def test_every_positive_window_preserves_duration(seconds):
    staged = stage_event_window_outcome(
        EventWindowOutcome(EVENT_SLOT, Window(seconds), "count"),
        inventory(),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )
    assert staged.declaration.horizon.seconds == seconds
