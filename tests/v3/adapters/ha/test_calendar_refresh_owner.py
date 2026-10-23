"""Calendar provider work is completed outside the synchronous cycle."""

import asyncio
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.heima.v3.adapters.ha.calendar_provider import HACalendarProvider
from custom_components.heima.v3.adapters.ha.calendar_refresh_owner import CalendarRefreshOwner
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline


class Clock:
    def __init__(self):
        self.now = datetime(2026, 10, 23, 12, tzinfo=UTC)

    def __call__(self):
        return self.now


class Timer:
    def __init__(self):
        self.pending = []

    def __call__(self, due, callback):
        entry = [due, callback, False]
        self.pending.append(entry)

        def cancel():
            entry[2] = True

        return cancel


class Services:
    def __init__(self, events):
        self.events = events
        self.calls = []
        self.block = None
        self.entered = None

    async def async_call(self, domain, service, data, *, blocking, return_response):
        self.calls.append((domain, service, data, blocking, return_response))
        if self.entered is not None:
            self.entered.set()
        if self.block is not None:
            await self.block.wait()
        return {"calendar.home": {"events": self.events}}


def build(events=()):
    cache = CalendarTimeline(("calendar.home",), ZoneInfo("Europe/Rome"))
    services = Services(list(events))
    clock = Clock()
    timer = Timer()
    changed = []
    owner = CalendarRefreshOwner(
        HACalendarProvider(services, cache),
        cache,
        {"calendar.home": None},
        clock=clock,
        schedule=timer,
        changed=changed.append,
    )
    return owner, cache, services, clock, timer, changed


@pytest.mark.asyncio
async def test_start_awaits_fresh_snapshot_and_schedules_known_boundary():
    owner, cache, services, _, timer, changed = build(
        [{"start": "2026-10-23T12:10:00Z", "end": "2026-10-23T12:20:00Z", "summary": "work"}]
    )
    assert cache.snapshot("calendar.home").status == "failed"
    await owner.start()
    assert cache.snapshot("calendar.home").status == "ready"
    assert len(services.calls) == 1
    assert timer.pending[-1][0] == "2026-10-23T12:09:59.000000+00:00"
    assert changed == ["calendar.home"]
    await owner.aclose()
    assert timer.pending[-1][2]


@pytest.mark.asyncio
async def test_change_refresh_replaces_timer_and_cycle_sees_new_snapshot():
    owner, cache, services, _, timer, changed = build()
    await owner.start()
    first = timer.pending[-1]
    services.events = [
        {"start": "2026-10-23T11:00:00Z", "end": "2026-10-23T13:00:00Z", "summary": "now"}
    ]
    await owner.refresh("calendar.home")
    assert first[2]
    assert tuple(
        item.summary
        for item in cache.active_now(
            "calendar.home", EvidenceInstant("2026-10-23T12:00:00.000000+00:00")
        ).windows
    ) == ("now",)
    assert changed == ["calendar.home", "calendar.home"]
    await owner.aclose()


@pytest.mark.asyncio
async def test_timer_refreshes_at_boundary_and_close_prevents_late_callbacks():
    owner, _, services, clock, timer, changed = build(
        [{"start": "2026-10-23T12:10:00Z", "end": "2026-10-23T12:20:00Z", "summary": "future"}]
    )
    await owner.start()
    due, callback, _ = timer.pending[-1]
    clock.now += timedelta(minutes=9, seconds=59)
    assert due == "2026-10-23T12:09:59.000000+00:00"
    callback()
    await asyncio.sleep(0)
    assert len(services.calls) == 2
    assert len(changed) == 2
    await owner.aclose()
    callback()
    await asyncio.sleep(0)
    assert len(services.calls) == 2


@pytest.mark.asyncio
async def test_parallel_change_refreshes_serialize_per_entity():
    owner, _, services, _, _, _ = build()
    await owner.start()
    services.entered = asyncio.Event()
    services.block = asyncio.Event()
    first = asyncio.create_task(owner.refresh("calendar.home"))
    await services.entered.wait()
    second = asyncio.create_task(owner.refresh("calendar.home"))
    await asyncio.sleep(0)
    assert len(services.calls) == 2
    services.block.set()
    await asyncio.gather(first, second)
    assert len(services.calls) == 3
    await owner.aclose()


@pytest.mark.asyncio
async def test_unknown_entity_and_unstarted_owner_fail_closed():
    owner, _, services, _, _, _ = build()
    with pytest.raises(RuntimeError, match="not active"):
        await owner.refresh("calendar.home")
    await owner.start()
    with pytest.raises(ValueError, match="staged horizon"):
        await owner.refresh("calendar.other")
    assert len(services.calls) == 1
    await owner.aclose()


@pytest.mark.asyncio
async def test_startup_notification_waits_for_every_registered_calendar():
    cache = CalendarTimeline(("calendar.home", "calendar.work"), ZoneInfo("Europe/Rome"))

    class MultiServices:
        async def async_call(self, _domain, _service, data, *, blocking, return_response):
            return {data["entity_id"]: {"events": []}}

    seen = []

    def changed(entity_id):
        assert cache.snapshot("calendar.home").status == "ready"
        assert cache.snapshot("calendar.work").status == "ready"
        seen.append(entity_id)

    owner = CalendarRefreshOwner(
        HACalendarProvider(MultiServices(), cache),
        cache,
        {"calendar.home": None, "calendar.work": None},
        clock=Clock(),
        schedule=Timer(),
        changed=changed,
    )
    await owner.start()
    assert seen == ["calendar.home", "calendar.work"]
    await owner.aclose()
