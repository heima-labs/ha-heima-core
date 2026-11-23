"""CA4-204: continued physical occupancy keeps its Layer-4 route."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_occupancy_cycle import (
    resolve_physical_occupancy_cycle,
)


@pytest.mark.spec("CA4-204/S3")
def test_continued_physical_room_uses_continued_route():
    room = Location("room", room_id="living")
    physical = build_house_fact(
        fact_type="occupancy.physical",
        value=True,
        where=room,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("analyzer", "room_occupancy.living", correlation_id="cycle"),
        confidence=0.5,
        evidence={"continued": True},
    ).fact
    definition = SimpleNamespace(
        resolver_id="room_occupancy:living",
        resolver_kind_id="room_occupancy",
        input_bindings=(SimpleNamespace(fact_type="occupancy.physical", where=room),),
    )
    node = SimpleNamespace(
        resolver_id=definition.resolver_id,
        output=SimpleNamespace(fact_type="occupancy", where=room),
    )
    semantic = SimpleNamespace(
        resolved_definitions=(SimpleNamespace(definition=definition),),
        dag=SimpleNamespace(ordered_nodes=(node,)),
    )
    states = Mock()
    states.current.return_value = SimpleNamespace(fact=physical)
    states.accept.return_value = None
    port = object()
    resolve_physical_occupancy_cycle(
        semantic, states, object(), {("occupancy", room): port}, lambda _: None
    )
    states.current.assert_called_once_with(state_identity_key("occupancy.physical", room))
    assert states.accept.call_args.kwargs["value"] == "present"
    assert states.accept.call_args.kwargs["evidence"] == {"route": "physical_continued"}
