"""Asynchronous HA calendar service extraction into the Layer-0 timeline."""

from collections.abc import Mapping
from datetime import date, datetime
from typing import Protocol

from ...contracts.instants import EvidenceInstant, parse_instant
from ...runtime.calendar_timeline import (
    CalendarEventDiagnostic,
    CalendarTimeline,
    RawCalendarEvent,
)


class HAServices(Protocol):
    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: Mapping[str, object],
        *,
        blocking: bool,
        return_response: bool,
    ) -> object: ...


def _raw_boundary(value: object) -> object:
    if type(value) is not str:
        return value
    try:
        if "T" in value or " " in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return date.fromisoformat(value)
    except ValueError:
        return value


def _raw_events(response: object, entity_id: str) -> tuple[RawCalendarEvent, ...]:
    if not isinstance(response, Mapping):
        raise ValueError("Calendar service returned no entity mapping")
    entity = response.get(entity_id)
    if not isinstance(entity, Mapping):
        raise ValueError("Calendar service omitted the requested entity")
    events = entity.get("events")
    if not isinstance(events, list):
        raise ValueError("Calendar service returned no event list")
    raw: list[RawCalendarEvent] = []
    for item in events:
        if not isinstance(item, Mapping):
            raw.append(RawCalendarEvent(None, None, None))
            continue
        raw.append(
            RawCalendarEvent(
                _raw_boundary(item.get("start")),
                _raw_boundary(item.get("end")),
                item.get("summary"),
            )
        )
    return tuple(raw)


class HACalendarProvider:
    """Refresh one registered timeline entity outside synchronous evaluation."""

    def __init__(self, services: HAServices, timeline: CalendarTimeline) -> None:
        if not callable(services.async_call) or type(timeline) is not CalendarTimeline:
            raise TypeError("HA calendar provider requires services and a timeline")
        self._services = services
        self._timeline = timeline

    async def refresh(
        self,
        entity_id: str,
        start: EvidenceInstant,
        end: EvidenceInstant,
    ) -> tuple[CalendarEventDiagnostic, ...] | None:
        """Return diagnostics on success, None on provider/response failure."""
        parse_instant(start)
        parse_instant(end)
        if end <= start:
            raise ValueError("Calendar refresh interval must be positive")
        # Fail early for a nonregistered entity, before calling an HA service.
        self._timeline.active_now(entity_id, start)
        try:
            response = await self._services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": entity_id,
                    "start_date_time": start,
                    "end_date_time": end,
                },
                blocking=True,
                return_response=True,
            )
            events = _raw_events(response, entity_id)
        except Exception:
            self._timeline.replace_failure(entity_id)
            return None
        return self._timeline.replace_success(entity_id, events, start)
