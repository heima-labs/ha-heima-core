"""Bind calendar refresh ownership to Home Assistant timers and state changes."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from importlib import import_module
from typing import Any

from ...contracts.instants import EvidenceInstant, parse_instant
from ...contracts.timing import Window
from ...runtime.calendar_timeline import CalendarTimeline
from .calendar_provider import HACalendarProvider
from .calendar_refresh_owner import CalendarRefreshOwner


class HALiveCalendarTimeline:
    def __init__(self, owner: CalendarRefreshOwner, unsubscribe: Callable[[], None]) -> None:
        self.owner = owner
        self._unsubscribe = unsubscribe
        self._closed = False

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._unsubscribe()
        await self.owner.aclose()


async def start_ha_calendar_timeline(
    hass: Any,
    timeline: CalendarTimeline,
    horizons: Mapping[str, Window | None],
    *,
    changed: Callable[[str], None],
) -> HALiveCalendarTimeline:
    """Fresh-fetch registered calendars, then subscribe to HA changes/timers."""
    if type(timeline) is not CalendarTimeline or not isinstance(horizons, Mapping):
        raise TypeError("HA calendar startup requires a staged timeline and horizons")
    event = import_module("homeassistant.helpers.event")
    ha_core = import_module("homeassistant.core")

    def schedule(when: EvidenceInstant, callback: Callable[[], None]) -> Callable[[], None]:
        @ha_core.callback
        def on_due(_now: datetime) -> None:
            callback()

        return event.async_track_point_in_utc_time(hass, on_due, parse_instant(when))

    owner = CalendarRefreshOwner(
        HACalendarProvider(hass.services, timeline),
        timeline,
        horizons,
        clock=lambda: datetime.now(UTC),
        schedule=schedule,
        changed=changed,
    )
    await owner.start()

    @ha_core.callback
    def state_changed(state_event: Any) -> None:
        entity_id = state_event.data.get("entity_id")
        if type(entity_id) is str:
            owner.request_refresh(entity_id)

    try:
        unsubscribe = event.async_track_state_change_event(hass, tuple(horizons), state_changed)
    except Exception:
        await owner.aclose()
        raise
    return HALiveCalendarTimeline(owner, unsubscribe)
