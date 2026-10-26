"""CA4-159 exact event producer inventory at Layer-0 staging."""

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)

ROOM_A = Location("room", room_id="a")
ROOM_B = Location("room", room_id="b")
EVENT = EventProducerDeclaration("actuator.manual_control", ROOM_A, "layer0.manual_control_ingress")


def compose(*events: EventProducerDeclaration, **changes: object):
    args = dict(
        type_claims=(),
        state_claims=(),
        event_declarations=events,
        room_ids=frozenset(("a", "b")),
        zone_ids=frozenset(),
    )
    args.update(changes)
    return compose_fact_producers(**args)


def test_exact_event_inventory_is_staged_and_indexed_by_type_and_location():
    other = EventProducerDeclaration(EVENT.fact_type, ROOM_B, EVENT.owner_id)
    result = compose(EVENT, other)
    assert result.event_claims == (EVENT, other)
    assert result.event_claims[0] is not EVENT
    assert result.event_claims[0].where is not EVENT.where
    assert result.event_by_key[(EVENT.fact_type, ROOM_A)] == EVENT
    assert result.event_by_key[(EVENT.fact_type, ROOM_B)] == other
    assert (EVENT.fact_type, Location("casa")) not in result.event_by_key
    with pytest.raises(TypeError):
        result.event_by_key[(EVENT.fact_type, ROOM_A)] = other


@pytest.mark.parametrize(
    "event,accepted",
    [
        (EVENT, True),
        (EventProducerDeclaration(EVENT.fact_type, ROOM_B, EVENT.owner_id), True),
        (
            EventProducerDeclaration(
                EVENT.fact_type, Location("room", room_id="missing"), EVENT.owner_id
            ),
            False,
        ),
        (EventProducerDeclaration("system.health", Location("casa"), "layer6.system_health"), True),
        (EventProducerDeclaration("unknown.event", ROOM_A, EVENT.owner_id), False),
        (EventProducerDeclaration(EVENT.fact_type, ROOM_A, "wrong.owner"), False),
        (
            EventProducerDeclaration(
                "actuator.channel_state.light", ROOM_A, "layer0.channel_observation"
            ),
            False,
        ),
    ],
)
def test_event_declaration_owner_kind_and_location_decision_table(event, accepted):
    if accepted:
        assert compose(event).event_claims == (event,)
    else:
        with pytest.raises(ValueError):
            compose(event)


def test_custom_event_type_claim_and_empty_inventory_boundary():
    empty = compose()
    assert empty.event_claims == ()
    assert len(empty.event_by_key) == 0
    custom = EventProducerDeclaration("custom.arrived", ROOM_A, "extension")
    result = compose(custom, type_claims=(FactTypeClaim("custom.*", "extension", "event"),))
    assert result.event_by_key[(custom.fact_type, ROOM_A)] == custom


def test_duplicate_exact_event_key_rejected_even_for_same_owner():
    with pytest.raises(ValueError, match="Duplicate exact event producer identity"):
        compose(EVENT, EVENT)


def test_restage_is_deterministic_and_failure_does_not_change_prior_inventory():
    before = compose(EVENT)
    with pytest.raises(ValueError):
        compose(EVENT, EVENT)
    after = compose(EVENT)
    assert before.event_claims == after.event_claims
    assert before.event_by_key == after.event_by_key


@pytest.mark.parametrize("events", [[], (None,), (EVENT, None)])
def test_event_snapshot_requires_concrete_tuple_of_declarations(events):
    with pytest.raises(TypeError):
        compose(event_declarations=events)


@pytest.mark.parametrize(
    "field,value",
    [
        ("fact_type", "custom.*"),
        ("fact_type", None),
        ("where", None),
        ("where", Location("room", room_id="\ud800")),
        ("owner_id", 1),
        ("owner_id", "\ud800"),
    ],
)
def test_event_declaration_shape_rejects_invalid_fields(field, value):
    args = dict(fact_type=EVENT.fact_type, where=EVENT.where, owner_id=EVENT.owner_id)
    args[field] = value
    with pytest.raises((TypeError, ValueError)):
        EventProducerDeclaration(**args)


def test_event_declarations_and_composition_are_frozen_and_slotted():
    result = compose(EVENT)
    for record, field in ((EVENT, "owner_id"), (result, "event_claims")):
        assert not hasattr(record, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, "changed")


@given(st.permutations(("a", "b")))
def test_event_declaration_order_does_not_change_exact_membership(rooms):
    events = tuple(
        EventProducerDeclaration(EVENT.fact_type, Location("room", room_id=room), EVENT.owner_id)
        for room in rooms
    )
    result = compose(*events)
    assert set(result.event_by_key) == {(EVENT.fact_type, ROOM_A), (EVENT.fact_type, ROOM_B)}


@given(st.text(alphabet="abcé😀 ", min_size=1, max_size=12))
def test_generated_duplicate_event_location_is_rejected(room):
    event = EventProducerDeclaration(
        EVENT.fact_type, Location("room", room_id=room), EVENT.owner_id
    )
    with pytest.raises(ValueError, match="Duplicate exact event producer identity"):
        compose(event, event, room_ids=frozenset((room,)))


def test_location_subclass_cannot_hide_duplicate_exact_event_key():
    class FalseKey(Location):
        @property
        def key(self):
            return ("casa",)

    other = EventProducerDeclaration(EVENT.fact_type, FalseKey("room", room_id="a"), EVENT.owner_id)
    with pytest.raises(ValueError, match="Duplicate exact event producer identity"):
        compose(EVENT, other)
