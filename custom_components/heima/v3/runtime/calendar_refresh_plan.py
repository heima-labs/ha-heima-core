"""Bounded per-entity calendar fetch and next wall-clock refresh planning."""

from dataclasses import dataclass
from datetime import timedelta

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.timing import Window
from .calendar_timeline import CalendarWindowRead

_PREFETCH_FLOOR = Window(3600)
_RETRY = Window(60)
_LEAD = timedelta(seconds=1)


@dataclass(frozen=True, slots=True)
class CalendarRefreshPlan:
    query_end: EvidenceInstant
    next_due: EvidenceInstant


def _before_or_at_boundary(now: EvidenceInstant, boundary: EvidenceInstant) -> EvidenceInstant:
    candidate = parse_instant(boundary) - _LEAD
    return format_instant(candidate) if candidate > parse_instant(now) else boundary


def plan_calendar_refresh(
    snapshot: CalendarWindowRead,
    now: EvidenceInstant,
    declared_horizon: Window | None,
) -> CalendarRefreshPlan:
    """Zero-horizon Sensors still fetch a bounded window to detect boundaries."""
    if type(snapshot) is not CalendarWindowRead:
        raise TypeError("Calendar refresh planning requires a timeline snapshot")
    parse_instant(now)
    if declared_horizon is not None and type(declared_horizon) is not Window:
        raise TypeError("Calendar horizon must be a staged Window or zero")
    width = (
        Window(max(_PREFETCH_FLOOR.seconds, declared_horizon.seconds))
        if declared_horizon
        else _PREFETCH_FLOOR
    )
    end = derive_instant(now, width)
    if isinstance(end, Unrepresentable):
        raise ValueError("Calendar prefetch horizon cannot be represented")
    if snapshot.status == "failed":
        retry = derive_instant(now, _RETRY)
        if isinstance(retry, Unrepresentable):
            raise ValueError("Calendar retry cannot be represented")
        return CalendarRefreshPlan(end, retry)
    due = _before_or_at_boundary(now, end)
    for window in snapshot.windows:
        for boundary in (window.start, window.end):
            if boundary > now:
                candidate = _before_or_at_boundary(now, boundary)
                if candidate < due:
                    due = candidate
    return CalendarRefreshPlan(end, due)
