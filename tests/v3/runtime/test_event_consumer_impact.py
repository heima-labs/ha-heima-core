"""CA4-159 exact event producer dependencies in composed impact."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.event_consumer_impact import (
    EventConsumerBinding,
    aggregate_event_consumer_impacts,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)

ROOM_A = Location("room", room_id="a")
ROOM_B = Location("room", room_id="b")
EVENT_A = EventProducerDeclaration("custom.arrival", ROOM_A, "owner.one")
EVENT_B = EventProducerDeclaration("custom.arrival", ROOM_B, "owner.one")


def _producers(*events, owner="owner.one"):
    return compose_fact_producers(
        type_claims=(FactTypeClaim("custom.arrival", owner, "event"),),
        state_claims=(),
        event_declarations=events,
        room_ids=frozenset(("a", "b")),
        zone_ids=frozenset(),
    )


def test_same_exact_event_producer_has_no_impact():
    binding = EventConsumerBinding("layer3", "learner.a", (EVENT_A.fact_type, ROOM_A))
    assert (
        aggregate_event_consumer_impacts((binding,), _producers(EVENT_A), _producers(EVENT_A)) == ()
    )


@pytest.mark.parametrize(
    ("candidate", "cause"),
    [
        (_producers(EVENT_B), "event producer missing"),
        (
            _producers(
                EventProducerDeclaration(EVENT_A.fact_type, ROOM_A, "owner.two"),
                owner="owner.two",
            ),
            "event producer owner changed",
        ),
    ],
)
def test_removed_or_replaced_exact_producer_breaks_consumer(candidate, cause):
    binding = EventConsumerBinding("layer3", "learner.a", (EVENT_A.fact_type, ROOM_A))
    result = aggregate_event_consumer_impacts((binding,), _producers(EVENT_A), candidate)
    assert len(result) == 1
    assert result[0].classification == "breaking"
    assert cause in result[0].cause


def test_two_removed_sources_yield_one_canonical_consumer_entry():
    active = _producers(EVENT_A, EVENT_B)
    bindings = (
        EventConsumerBinding("layer3", "learner.a", (EVENT_A.fact_type, ROOM_A)),
        EventConsumerBinding("layer3", "learner.a", (EVENT_B.fact_type, ROOM_B)),
    )
    first = aggregate_event_consumer_impacts(bindings, active, _producers())
    assert first == aggregate_event_consumer_impacts(bindings[::-1], active, _producers())
    assert len(first) == 1 and first[0].classification == "breaking"
    assert "('room', 'a')" in first[0].cause and "('room', 'b')" in first[0].cause


def test_active_missing_and_duplicate_binding_reject():
    binding = EventConsumerBinding("layer3", "learner.a", (EVENT_A.fact_type, ROOM_A))
    with pytest.raises(ValueError, match="active event producer missing"):
        aggregate_event_consumer_impacts((binding,), _producers(), _producers())
    with pytest.raises(ValueError, match="repeats an exact event source"):
        aggregate_event_consumer_impacts((binding, binding), _producers(EVENT_A), _producers())


def test_empty_binding_inventory_and_invalid_source_shape():
    assert aggregate_event_consumer_impacts((), _producers(), _producers()) == ()
    with pytest.raises(ValueError, match="exact source"):
        EventConsumerBinding("layer3", "learner.a", (EVENT_A.fact_type, "a"))


@settings(max_examples=30)
@given(
    st.lists(
        st.text(alphabet="abc012", min_size=1, max_size=8), min_size=1, max_size=7, unique=True
    )
)
def test_property_every_distinct_consumer_breaks_on_event_removal(ids):
    bindings = tuple(
        EventConsumerBinding("layer3", consumer_id, (EVENT_A.fact_type, ROOM_A))
        for consumer_id in ids
    )
    result = aggregate_event_consumer_impacts(bindings, _producers(EVENT_A), _producers())
    assert {entry.consumer_id for entry in result} == set(ids)
    assert all(entry.classification == "breaking" for entry in result)
