"""CA4-159 declarations for the two reviewed casa semantic transition adapters."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.semantic_transition_event_declarations import (
    StagedCasaTransitionAdapter,
    casa_transition_event_declarations,
)

CASA = Location("casa")
OWNER = "layer4.semantic_resolver"


def _adapter(
    fact_type: str,
    *,
    where: Location = CASA,
    owner: str = OWNER,
    resolver_kind_id: str | None = None,
):
    if resolver_kind_id is None:
        resolver_kind_id = {"occupancy": "casa_occupancy", "presence": "presence"}.get(
            fact_type, "activity"
        )
    return StagedCasaTransitionAdapter(StaticStateClaim(fact_type, where, owner), resolver_kind_id)


def _event_types(*adapters: StagedCasaTransitionAdapter):
    return tuple(event.fact_type for event in casa_transition_event_declarations(tuple(adapters)))


@pytest.mark.parametrize(
    "adapters,expected",
    [
        ((), ()),
        ((_adapter("occupancy"),), ("occupancy.departure", "occupancy.return")),
        ((_adapter("presence"),), ("presence.departure", "presence.return")),
        (
            (_adapter("presence"), _adapter("occupancy")),
            (
                "occupancy.departure",
                "occupancy.return",
                "presence.departure",
                "presence.return",
            ),
        ),
    ],
)
def test_only_staged_casa_adapters_declare_reviewed_episode_types(adapters, expected):
    assert _event_types(*adapters) == expected


def test_declarations_preserve_exact_casa_location_and_staged_owner():
    events = casa_transition_event_declarations((_adapter("occupancy", owner="resolver.owner"),))
    assert tuple((event.fact_type, event.where, event.owner_id) for event in events) == (
        ("occupancy.departure", CASA, "resolver.owner"),
        ("occupancy.return", CASA, "resolver.owner"),
    )
    producers = compose_fact_producers(
        type_claims=(FactTypeClaim("occupancy.*", "resolver.owner", "event"),),
        state_claims=(),
        event_declarations=events,
        room_ids=frozenset(),
        zone_ids=frozenset(),
    )
    assert len(producers.event_by_key) == 2
    assert ("occupancy.departure", Location("room", room_id="x")) not in producers.event_by_key


@pytest.mark.parametrize(
    "claim",
    [
        StaticStateClaim("occupancy", Location("room", room_id="living"), OWNER),
        StaticStateClaim("presence", Location("room", room_id="living"), OWNER),
        StaticStateClaim("activity.cooking", CASA, OWNER),
    ],
)
def test_unreviewed_scope_or_state_output_cannot_install_adapter(claim):
    with pytest.raises(ValueError, match="reviewed casa state output"):
        StagedCasaTransitionAdapter(claim, "casa_occupancy")


def test_duplicate_adapter_rejected_instead_of_duplicate_event_claims():
    with pytest.raises(ValueError, match="Duplicate casa transition adapter"):
        _event_types(_adapter("occupancy"), _adapter("occupancy"))


def test_casa_state_from_wrong_resolver_kind_cannot_install_adapter():
    with pytest.raises(ValueError, match="reviewed resolver kind"):
        _adapter("occupancy", resolver_kind_id="room_occupancy")


def test_concrete_immutable_tuple_required_for_staged_snapshot():
    with pytest.raises(TypeError):
        casa_transition_event_declarations([_adapter("occupancy")])
    with pytest.raises(TypeError):
        casa_transition_event_declarations((StaticStateClaim("occupancy", CASA, OWNER),))


@settings(max_examples=20)
@given(st.lists(st.sampled_from(["occupancy", "presence"]), unique=True, max_size=2))
def test_property_declaration_order_is_independent_of_adapter_order(kinds):
    adapters = tuple(_adapter(kind) for kind in kinds)
    assert casa_transition_event_declarations(adapters) == casa_transition_event_declarations(
        tuple(reversed(adapters))
    )
    assert len(casa_transition_event_declarations(adapters)) == 2 * len(kinds)
