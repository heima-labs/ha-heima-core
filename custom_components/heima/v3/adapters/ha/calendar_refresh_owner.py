"""HA event-loop owner for asynchronous calendar timeline refreshes."""

import asyncio
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Protocol

from ...contracts.instants import EvidenceInstant, format_instant, parse_instant
from ...contracts.timing import Window
from ...runtime.calendar_refresh_plan import plan_calendar_refresh
from ...runtime.calendar_timeline import CalendarTimeline
from .calendar_provider import HACalendarProvider


class CalendarTimer(Protocol):
    def __call__(
        self, when: EvidenceInstant, callback: Callable[[], None]
    ) -> Callable[[], None]: ...


class CalendarRefreshOwner:
    """Refresh before cycles, on HA changes, at boundaries, and before expiry."""

    def __init__(
        self,
        provider: HACalendarProvider,
        timeline: CalendarTimeline,
        horizons: Mapping[str, Window | None],
        *,
        clock: Callable[[], datetime],
        schedule: CalendarTimer,
        changed: Callable[[str], None],
    ) -> None:
        if (
            type(provider) is not HACalendarProvider
            or type(timeline) is not CalendarTimeline
            or not isinstance(horizons, Mapping)
            or not callable(clock)
            or not callable(schedule)
            or not callable(changed)
        ):
            raise TypeError("Calendar refresh owner requires live ports and staged horizons")
        self._provider = provider
        self._timeline = timeline
        self._horizons = dict(horizons)
        for entity_id, horizon in self._horizons.items():
            timeline.snapshot(entity_id)
            plan_calendar_refresh(timeline.snapshot(entity_id), format_instant(clock()), horizon)
        self._clock = clock
        self._schedule = schedule
        self._changed = changed
        self._locks = {entity_id: asyncio.Lock() for entity_id in self._horizons}
        self._timers: dict[str, Callable[[], None]] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._closed = False
        self._started = False
        self._starting = False

    async def start(self) -> None:
        """Await fresh provider attempts before any calendar-dependent cycle."""
        if self._started or self._closed:
            raise RuntimeError("Calendar refresh owner already started or closed")
        self._started = True
        self._starting = True
        try:
            for entity_id in self._horizons:
                await self.refresh(entity_id)
        finally:
            self._starting = False
        for entity_id in self._horizons:
            self._changed(entity_id)

    def _cancel_timer(self, entity_id: str) -> None:
        cancel = self._timers.pop(entity_id, None)
        if cancel is not None:
            cancel()

    def request_refresh(self, entity_id: str) -> None:
        """Schedule an HA state-change refresh, tracked for orderly close."""
        if entity_id not in self._horizons or self._closed or not self._started:
            return
        task = asyncio.create_task(self.refresh(entity_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def refresh(self, entity_id: str) -> None:
        """Serialize one entity's provider calls and replace its due timer."""
        try:
            horizon = self._horizons[entity_id]
        except KeyError as error:
            raise ValueError("Calendar entity has no staged horizon") from error
        if not self._started or self._closed:
            raise RuntimeError("Calendar refresh owner is not active")
        async with self._locks[entity_id]:
            if self._closed:
                return
            self._cancel_timer(entity_id)
            at = format_instant(self._clock())
            query = plan_calendar_refresh(self._timeline.snapshot(entity_id), at, horizon)
            await self._provider.refresh(entity_id, at, query.query_end)
            if self._closed:
                return
            now = format_instant(self._clock())
            plan = plan_calendar_refresh(self._timeline.snapshot(entity_id), now, horizon)
            query_expiry = parse_instant(query.query_end) - timedelta(seconds=1)
            due = min(plan.next_due, format_instant(query_expiry))
            if due <= now:
                due = now

            def timer_callback() -> None:
                self.request_refresh(entity_id)

            self._timers[entity_id] = self._schedule(due, timer_callback)
            if not self._starting:
                self._changed(entity_id)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        for entity_id in tuple(self._timers):
            self._cancel_timer(entity_id)
        if self._tasks:
            await asyncio.gather(*tuple(self._tasks), return_exceptions=True)
