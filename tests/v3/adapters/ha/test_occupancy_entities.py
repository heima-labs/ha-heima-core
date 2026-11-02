"""Committed occupancy catalog and value changes remain separate."""

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.occupancy_entities import (
    OccupancyEntityFeed,
)
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.committed_state_observers import (
    CommittedStateObservers,
)

WHEN = "2026-11-02T00:00:00.000000+00:00"


def _preview(*, room_name="Living", room=True):
    where = Location("room", room_id="living")
    claims = [SimpleNamespace(fact_type="occupancy", where=Location("casa"))]
    if room:
        claims.append(SimpleNamespace(fact_type="occupancy", where=where))
    return SimpleNamespace(
        semantic=SimpleNamespace(state_claims=claims),
        registry=SimpleNamespace(
            rooms=SimpleNamespace(
                by_id={
                    "living": SimpleNamespace(
                        ha_area_id="area_living", display_name=room_name
                    )
                }
            )
        ),
    )


def _fact(where, value):
    return build_house_fact(
        fact_type="occupancy",
        value=value,
        where=where,
        when=WHEN,
        source=FactSource("semantic_resolver", "lab", correlation_id="cycle"),
        confidence=1,
        available=True,
    ).fact


@pytest.mark.asyncio
async def test_catalog_rename_and_removal_keep_stable_ids_and_redeclare():
    feed = OccupancyEntityFeed()
    hub = CommittedStateObservers()
    catalogs = []
    feed.listen_catalog(lambda: catalogs.append(tuple(feed.definitions)))
    feed.activate(_preview(), hub)
    room_id = "heima_v3_occupancy_room_living"
    house_id = "heima_v3_occupancy_casa"
    assert set(feed.definitions) == {room_id, house_id}
    values = []
    feed.listen_fact(values.append)
    current = {
        feed.definitions[room_id].fact_key: SimpleNamespace(
            fact=_fact(Location("room", room_id="living"), "present")
        ),
        feed.definitions[house_id].fact_key: SimpleNamespace(
            fact=_fact(Location("casa"), "present")
        ),
    }
    hub.publish(WHEN, current.get)
    assert feed.facts == {}
    await asyncio.sleep(0)
    assert set(values) == {room_id, house_id}
    assert feed.facts[room_id].value == "present"
    feed.activate(_preview(room_name="Lounge"), hub)
    assert feed.definitions[room_id].display_name == "Lounge"
    assert set(feed.definitions) == {room_id, house_id}
    feed.activate(_preview(room=False), hub)
    assert room_id not in feed.definitions and room_id not in feed.facts
    assert catalogs[-1] == (house_id,)
