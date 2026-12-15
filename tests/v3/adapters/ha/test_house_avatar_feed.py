"""CA4-189 avatar facts come only from committed-state observers."""

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.house_avatar_feed import HouseAvatarFeed
from custom_components.heima.v3.adapters.ha.occupancy_entities import OccupancyEntityFeed
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.committed_state_observers import (
    CommittedStateObservers,
)
from custom_components.heima.v3.runtime.house_avatar import AVATAR_FACT_TYPES, select_avatar_state
from tests.v3.adapters.ha.test_occupancy_entities import WHEN, _preview
from tests.v3.runtime.test_house_avatar import ABSENCE, _fact


@pytest.mark.asyncio
@pytest.mark.spec("CA4-189/S1")
async def test_avatar_keys_join_the_occupancy_redeclaration_and_track_commits():
    occupancy = OccupancyEntityFeed()
    avatar = HouseAvatarFeed()
    hub = CommittedStateObservers()
    casa = Location("casa")
    declarations = avatar.declarations()
    assert tuple(subscription.fact_key.fact_type for subscription, _ in declarations) == (
        *AVATAR_FACT_TYPES,
    )
    assert all(subscription.fact_key.where == casa for subscription, _ in declarations)
    occupancy.activate(_preview(room=False), hub, declarations)
    absence = SimpleNamespace(fact=_fact("household.planned_absence", ABSENCE))
    current = {
        state_identity_key("occupancy", casa): SimpleNamespace(fact=_fact("occupancy", "present")),
        state_identity_key("household.planned_absence", casa): absence,
        state_identity_key("presence", casa): SimpleNamespace(fact=_fact("presence", "away")),
    }
    hub.publish(WHEN, current.get)
    assert avatar.facts == {}
    await asyncio.sleep(0)
    assert occupancy.facts["heima_v3_occupancy_casa"].value == "present"
    assert select_avatar_state(avatar.facts) == "vacation"
    del current[state_identity_key("household.planned_absence", casa)]
    occupancy.activate(_preview(room=False), hub, avatar.declarations())
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert select_avatar_state(avatar.facts) == "away"
    avatar.clear()
    assert select_avatar_state(avatar.facts) == "home"
