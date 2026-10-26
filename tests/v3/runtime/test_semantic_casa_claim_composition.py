"""Compose reviewed Layer-4 casa state and transition event claims with Layer 2."""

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
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.semantic_casa_claim_composition import (
    compose_semantic_casa_claims,
)
from custom_components.heima.v3.runtime.semantic_transition_event_declarations import (
    StagedCasaTransitionAdapter,
)

CASA = Location("casa")
ROOM = Location("room", room_id="living")
OWNER = "layer4.semantic_resolver"


def _adapter(kind: str, owner: str = OWNER) -> StagedCasaTransitionAdapter:
    fact_type = "occupancy" if kind == "casa_occupancy" else "presence"
    return StagedCasaTransitionAdapter(StaticStateClaim(fact_type, CASA, owner), kind)


def _base(
    *,
    type_claims: tuple[FactTypeClaim, ...] = (),
    state_claims: tuple[StaticStateClaim, ...] = (),
    events: tuple[EventProducerDeclaration, ...] = (),
):
    return compose_fact_producers(
        type_claims=type_claims,
        state_claims=state_claims,
        event_declarations=events,
        room_ids=frozenset(("living",)),
        zone_ids=frozenset(),
    )


def _compose(base, *adapters):
    return compose_semantic_casa_claims(
        base,
        tuple(adapters),
        room_ids=frozenset(("living",)),
        zone_ids=frozenset(),
    )


def test_both_casa_outputs_install_state_and_four_exact_event_claims_atomically():
    result = _compose(_base(), _adapter("presence"), _adapter("casa_occupancy"))
    assert {(state.fact_type, state.where, state.owner_id) for state in result.state_claims} == {
        ("occupancy", CASA, OWNER),
        ("presence", CASA, OWNER),
    }
    assert set(result.event_by_key) == {
        ("occupancy.departure", CASA),
        ("occupancy.return", CASA),
        ("presence.departure", CASA),
        ("presence.return", CASA),
    }
    assert all(event.owner_id == OWNER for event in result.event_claims)
    assert result.resolve_type("occupancy", OWNER).emission_kind == "state"
    assert result.resolve_type("presence.departure", OWNER).emission_kind == "event"
    assert ("presence.departure", ROOM) not in result.event_by_key


def test_no_adapter_installs_no_semantic_claim_and_preserves_base_producers():
    health = EventProducerDeclaration("system.health", CASA, "layer6.system_health")
    base = _base(events=(health,))
    result = _compose(base)
    assert result.state_claims == base.state_claims
    assert result.event_claims == base.event_claims
    with pytest.raises(ValueError, match="no composed producer claim"):
        result.resolve_type("occupancy.departure", OWNER)


def test_single_adapter_installs_only_its_own_state_and_two_events():
    result = _compose(_base(), _adapter("casa_occupancy"))
    assert tuple(state.fact_type for state in result.state_claims) == ("occupancy",)
    assert tuple(event.fact_type for event in result.event_claims) == (
        "occupancy.departure",
        "occupancy.return",
    )


def test_removed_adapter_breaks_existing_exact_episode_consumer():
    active = _compose(_base(), _adapter("presence"))
    candidate = _compose(_base())
    consumer = EventConsumerBinding("layer3", "absence_learner", ("presence.departure", CASA))
    impacts = aggregate_event_consumer_impacts((consumer,), active, candidate)
    assert len(impacts) == 1
    assert impacts[0].classification == "breaking"
    assert "event producer missing" in impacts[0].cause


def test_existing_room_claim_with_same_owner_remains_and_casa_is_added():
    base = _base(
        type_claims=(FactTypeClaim("occupancy", OWNER, "state"),),
        state_claims=(StaticStateClaim("occupancy", ROOM, OWNER),),
    )
    result = _compose(base, _adapter("casa_occupancy"))
    assert {(state.fact_type, state.where) for state in result.state_claims} == {
        ("occupancy", ROOM),
        ("occupancy", CASA),
    }


@pytest.mark.parametrize(
    "base,adapter",
    [
        (
            _base(type_claims=(FactTypeClaim("occupancy", "other.owner", "state"),)),
            _adapter("casa_occupancy"),
        ),
        (
            _base(
                type_claims=(FactTypeClaim("occupancy", OWNER, "state"),),
                state_claims=(StaticStateClaim("occupancy", CASA, OWNER),),
            ),
            _adapter("casa_occupancy"),
        ),
        (
            _base(
                type_claims=(FactTypeClaim("presence.departure", "other.owner", "event"),),
                events=(EventProducerDeclaration("presence.departure", CASA, "other.owner"),),
            ),
            _adapter("presence"),
        ),
    ],
)
def test_base_type_owner_or_exact_key_conflict_rejects_whole_candidate(base, adapter):
    original_states = base.state_claims
    original_events = base.event_claims
    with pytest.raises(ValueError):
        _compose(base, adapter)
    assert base.state_claims == original_states
    assert base.event_claims == original_events


def test_duplicate_or_invalid_adapter_snapshot_rejects():
    with pytest.raises(ValueError, match="Duplicate casa transition adapter"):
        _compose(_base(), _adapter("presence"), _adapter("presence"))
    with pytest.raises(TypeError, match="immutable tuple"):
        compose_semantic_casa_claims(
            _base(), [_adapter("presence")], room_ids=frozenset(), zone_ids=frozenset()
        )
    with pytest.raises(TypeError, match="staged base producer"):
        _compose(object(), _adapter("presence"))


@settings(max_examples=20)
@given(st.lists(st.sampled_from(["casa_occupancy", "presence"]), unique=True, max_size=2))
def test_property_permuting_installed_adapters_keeps_same_exact_inventory(kinds):
    adapters = tuple(_adapter(kind) for kind in kinds)
    first = _compose(_base(), *adapters)
    second = _compose(_base(), *reversed(adapters))
    assert first.state_claims == second.state_claims
    assert first.event_claims == second.event_claims
    assert len(first.event_by_key) == 2 * len(kinds)
