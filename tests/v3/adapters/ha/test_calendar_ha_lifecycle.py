"""HA timer and state-change hookup for the live calendar timeline."""

import asyncio
import sys
from types import ModuleType, SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from custom_components.heima.v3.adapters.ha.calendar_ha_lifecycle import (
    start_ha_calendar_timeline,
)
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline


class Services:
    def __init__(self):
        self.calls = []

    async def async_call(self, domain, service, data, *, blocking, return_response):
        self.calls.append((domain, service, data, blocking, return_response))
        return {"calendar.home": {"events": []}}


@pytest.mark.asyncio
async def test_startup_fetches_before_subscription_and_change_refreshes(monkeypatch):
    services = Services()
    hass = SimpleNamespace(services=services)
    registered = []
    cancelled = []

    def timer(_hass, _callback, _when):
        return lambda: cancelled.append("timer")

    def subscribe(_hass, entities, callback):
        assert entities == ("calendar.home",)
        assert len(services.calls) == 1
        registered.append(callback)
        return lambda: cancelled.append("subscription")

    homeassistant = ModuleType("homeassistant")
    helpers = ModuleType("homeassistant.helpers")
    core = ModuleType("homeassistant.core")
    event = ModuleType("homeassistant.helpers.event")
    core.callback = lambda function: function
    event.async_track_point_in_utc_time = timer
    event.async_track_state_change_event = subscribe
    monkeypatch.setitem(sys.modules, "homeassistant", homeassistant)
    monkeypatch.setitem(sys.modules, "homeassistant.helpers", helpers)
    monkeypatch.setitem(sys.modules, "homeassistant.core", core)
    monkeypatch.setitem(sys.modules, "homeassistant.helpers.event", event)
    cache = CalendarTimeline(("calendar.home",), ZoneInfo("Europe/Rome"))
    changed = []
    lifecycle = await start_ha_calendar_timeline(
        hass, cache, {"calendar.home": None}, changed=changed.append
    )
    assert cache.snapshot("calendar.home").status == "ready"
    registered[0](SimpleNamespace(data={"entity_id": "calendar.home"}))
    await asyncio.sleep(0)
    assert len(services.calls) == 2
    assert changed == ["calendar.home", "calendar.home"]
    await lifecycle.aclose()
    assert cancelled.count("subscription") == 1
    assert "timer" in cancelled
    await lifecycle.aclose()
    assert cancelled.count("subscription") == 1
