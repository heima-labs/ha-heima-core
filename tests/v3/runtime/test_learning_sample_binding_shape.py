"""Cross-declaration checks for a Layer-3 SampleBinding shape."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_asof_feature_staging import (
    AsOfStateFeature,
    stage_asof_state_features,
)
from custom_components.heima.v3.runtime.learning_causal_sequence_feature_staging import (
    CausalSequenceFeature,
    stage_causal_sequence_features,
)
from custom_components.heima.v3.runtime.learning_event_occurrence_anchor_staging import (
    EventOccurrenceAnchor,
    stage_event_occurrence_anchor,
)
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_interval_anchor_staging import (
    IntervalAnchor,
    stage_interval_anchor,
)
from custom_components.heima.v3.runtime.learning_point_outcome_staging import (
    PointOutcome,
    stage_point_outcome,
)
from custom_components.heima.v3.runtime.learning_sample_binding_shape import (
    NoOutcome,
    StagedSampleBindingShape,
    assemble_sample_binding_shape,
)
from custom_components.heima.v3.runtime.learning_state_transition_anchor_staging import (
    StateTransitionAnchor,
    stage_state_transition_anchor,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("temperature.indoor", ROOM)
EVENT = FactSlot("motion.episode", ROOM)
ROOMS = frozenset(("kitchen",))


def _pieces():
    producers = compose_fact_producers(
        type_claims=(
            FactTypeClaim(STATE.fact_type, "state_owner", "state"),
            FactTypeClaim(EVENT.fact_type, "event_owner", "event"),
        ),
        state_claims=(StaticStateClaim(STATE.fact_type, ROOM, "state_owner"),),
        event_declarations=(EventProducerDeclaration(EVENT.fact_type, ROOM, "event_owner"),),
        room_ids=ROOMS,
        zone_ids=frozenset(),
    )
    asof = stage_asof_state_features(
        (AsOfStateFeature("value", STATE, True, None),),
        producers,
        room_ids=ROOMS,
        zone_ids=frozenset(),
        missing_representation_ids=frozenset(),
    )[0]
    sequence = stage_causal_sequence_features(
        (CausalSequenceFeature("value", EVENT, True, None, Window(60), 2),),
        producers,
        room_ids=ROOMS,
        zone_ids=frozenset(),
        missing_representation_ids=frozenset(),
        max_sequence_items=2,
    )[0]
    point_now = stage_point_outcome(
        PointOutcome(STATE, None), producers, room_ids=ROOMS, zone_ids=frozenset()
    )
    point_future = stage_point_outcome(
        PointOutcome(STATE, Window(1)), producers, room_ids=ROOMS, zone_ids=frozenset()
    )
    interval = stage_interval_anchor(IntervalAnchor(Window(300)))
    transition = stage_state_transition_anchor(
        StateTransitionAnchor(STATE), producers, room_ids=ROOMS, zone_ids=frozenset()
    )
    occurrence = stage_event_occurrence_anchor(
        EventOccurrenceAnchor(EVENT), producers, room_ids=ROOMS, zone_ids=frozenset()
    )
    return asof, sequence, point_now, point_future, interval, transition, occurrence


def _assemble(**changes):
    asof, _, point_now, _, interval, _, _ = _pieces()
    args = dict(
        binding_id="binding",
        version=1,
        anchor=interval,
        features=(asof,),
        outcome=point_now,
        usage="analysis_only",
    )
    args.update(changes)
    return assemble_sample_binding_shape(**args)


def test_interval_allows_anchor_instant_point_and_empty_features():
    shape = _assemble(features=())
    assert shape.features == ()
    assert shape.outcome.declaration.horizon is None


@pytest.mark.parametrize("anchor_index", (5, 6))
def test_transition_or_event_anchor_requires_future_point(anchor_index):
    pieces = _pieces()
    with pytest.raises(ValueError, match="positive PointOutcome horizon"):
        _assemble(anchor=pieces[anchor_index], outcome=pieces[2])
    assert _assemble(anchor=pieces[anchor_index], outcome=pieces[3]).outcome is pieces[3]


def test_duplicate_name_across_feature_kinds_rejected():
    asof, sequence, *_ = _pieces()
    with pytest.raises(ValueError, match="duplicate feature name"):
        _assemble(features=(asof, sequence))


def test_structural_no_outcome_does_not_claim_family_admission():
    assert type(_assemble(outcome=NoOutcome()).outcome) is NoOutcome


@pytest.mark.parametrize(
    "changes,exception",
    [
        ({"binding_id": ""}, ValueError),
        ({"version": 0}, ValueError),
        ({"version": True}, ValueError),
        ({"usage": "other"}, ValueError),
        ({"features": []}, TypeError),
        ({"features": (object(),)}, TypeError),
        ({"anchor": object()}, TypeError),
        ({"outcome": object()}, TypeError),
    ],
)
def test_invalid_shape_rejected(changes, exception):
    with pytest.raises(exception):
        _assemble(**changes)


def test_staged_shape_constructor_is_sealed():
    shape = _assemble()
    with pytest.raises(TypeError, match="Assemble"):
        StagedSampleBindingShape(
            shape.binding_id,
            shape.version,
            shape.anchor,
            shape.features,
            shape.outcome,
            shape.usage,
        )


@settings(max_examples=25, derandomize=True)
@given(st.integers(min_value=1, max_value=2**20))
def test_positive_versions_are_preserved(version):
    assert _assemble(version=version).version == version
