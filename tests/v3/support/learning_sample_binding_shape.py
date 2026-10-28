"""Shared builders extracted from runtime/test_learning_sample_binding_shape.py."""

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


def pieces():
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


def assemble(**changes):
    asof, _, point_now, _, interval, _, _ = pieces()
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
