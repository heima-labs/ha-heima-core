"""Stage bounded causal sequences against exact state and event producers."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_causal_sequence_feature_staging import (
    CausalSequenceFeature,
    StagedCausalSequenceFeature,
    stage_causal_sequence_features,
)
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("temperature.indoor", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _producers(*, event_declared=True):
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("temperature.indoor", "sensor.temp", "state"),
            FactTypeClaim("motion.episode", "semantic.motion", "event"),
        ),
        state_claims=(StaticStateClaim("temperature.indoor", ROOM, "sensor.temp"),),
        event_declarations=(
            (EventProducerDeclaration("motion.episode", ROOM, "semantic.motion"),)
            if event_declared
            else ()
        ),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
    )


def _stage(features, *, cap=3, event_declared=True, registered=frozenset({"missing"})):
    return stage_causal_sequence_features(
        features,
        _producers(event_declared=event_declared),
        room_ids=frozenset({"kitchen", "bedroom"}),
        zone_ids=frozenset(),
        missing_representation_ids=registered,
        max_sequence_items=cap,
    )


def _feature(name="history", source=STATE, *, count=1, required=True, representation=None):
    return CausalSequenceFeature(name, source, required, representation, Window(60), count)


def test_state_and_event_sequences_stage_exact_claims_and_bounded_limit():
    state, event = _stage((_feature(), _feature("events", EVENT, count=3)))
    assert (state.source.owner_id, event.source.owner_id) == ("sensor.temp", "semantic.motion")
    assert (state.declaration.max_items, event.declaration.max_items) == (1, 3)
    assert event.declaration.window.seconds == 60


def test_staged_sequence_cannot_be_fabricated():
    valid = _stage((_feature(),))[0]
    with pytest.raises(TypeError, match="Stage a causal sequence"):
        StagedCausalSequenceFeature(valid.declaration, valid.source)


@pytest.mark.parametrize(
    ("count", "cap", "error", "message"),
    [
        (0, 3, ValueError, "max_items"),
        (1, 3, None, ""),
        (3, 3, None, ""),
        (4, 3, ValueError, "max_items"),
        (True, 3, TypeError, "max_items"),
        (1, 0, ValueError, "budget"),
        (1, -1, ValueError, "budget"),
        (1, True, TypeError, "budget"),
    ],
)
def test_sequence_count_and_budget_boundaries(count, cap, error, message):
    if error is None:
        assert len(_stage((_feature(count=count),), cap=cap)) == 1
    else:
        with pytest.raises(error, match=message):
            _stage((_feature(count=count),), cap=cap)


@pytest.mark.parametrize(
    ("feature", "error", "message"),
    [
        (_feature("", STATE), ValueError, "name"),
        (_feature(required=True, representation="missing"), ValueError, "required"),
        (_feature(required=False), ValueError, "optional"),
        (_feature(required=False, representation="unknown"), ValueError, "registered"),
        (
            _feature(source=FactSlot("motion.episode", Location("room", room_id="bedroom"))),
            ValueError,
            "exact event",
        ),
        (
            _feature(source=FactSlot("temperature.indoor", Location("casa"))),
            ValueError,
            "exact state",
        ),
        (_feature(source=FactSlot("unknown.episode", ROOM)), ValueError, "no producer"),
        (CausalSequenceFeature("bad", STATE, True, None, 60, 1), TypeError, "Window"),
        (CausalSequenceFeature("bad", STATE, 1, None, Window(60), 1), TypeError, "requiredness"),
    ],
)
def test_invalid_sequence_metadata_or_source_rejected(feature, error, message):
    with pytest.raises(error, match=message):
        _stage((feature,))


def test_event_type_claim_without_exact_declaration_rejected():
    with pytest.raises(ValueError, match="exact event"):
        _stage((_feature(source=EVENT),), event_declared=False)


def test_empty_duplicate_and_wrong_collection_boundaries():
    assert _stage(()) == ()
    with pytest.raises(ValueError, match="duplicate"):
        _stage((_feature(), _feature()))
    with pytest.raises(TypeError, match="tuple"):
        _stage([_feature()])


def test_invalid_forged_window_is_revalidated_at_staging():
    window = object.__new__(Window)
    object.__setattr__(window, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        _stage((CausalSequenceFeature("history", STATE, True, None, window, 1),))


@settings(max_examples=30, derandomize=True)
@given(st.integers(min_value=1, max_value=100))
def test_property_limit_is_admitted_exactly_through_caller_budget(count):
    assert len(_stage((_feature(count=count),), cap=count)) == 1
    with pytest.raises(ValueError, match="max_items"):
        _stage((_feature(count=count + 1),), cap=count)
