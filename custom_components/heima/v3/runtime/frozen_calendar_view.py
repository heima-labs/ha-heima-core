"""Freeze declared calendar reads at one intake barrier without HA I/O."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from ..contracts.calendar_views import CalendarViewRequirement
from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from .calendar_timeline import CalendarTimeline, CalendarWindowRead


@dataclass(frozen=True, slots=True, init=False)
class FrozenCalendarView:
    barrier: CycleInputBarrier
    requirement_ids: frozenset[str]
    fingerprint: str
    _active: Mapping[str, CalendarWindowRead]
    _upcoming: Mapping[str, CalendarWindowRead]

    def __init__(self) -> None:
        raise TypeError("Freeze a staged calendar view at its intake barrier")

    def active(self, requirement_id: str) -> CalendarWindowRead:
        try:
            return self._active[requirement_id]
        except KeyError as error:
            raise ValueError("Calendar view requirement was not staged") from error

    def upcoming(self, requirement_id: str) -> CalendarWindowRead:
        try:
            return self._upcoming[requirement_id]
        except KeyError as error:
            raise ValueError("Calendar view requirement was not staged") from error


def freeze_calendar_view(
    barrier: CycleInputBarrier,
    requirements: tuple[CalendarViewRequirement, ...],
    timeline: CalendarTimeline,
) -> FrozenCalendarView:
    """Read only bounded process-local cache views once, then detach them."""
    if type(barrier) is not CycleInputBarrier or type(requirements) is not tuple:
        raise TypeError("Calendar view needs an intake barrier and immutable requirements")
    if type(timeline) is not CalendarTimeline:
        raise TypeError("Calendar view needs the staged timeline cache")
    seen: set[str] = set()
    active: dict[str, CalendarWindowRead] = {}
    upcoming: dict[str, CalendarWindowRead] = {}
    for requirement in requirements:
        if type(requirement) is not CalendarViewRequirement:
            raise TypeError("Calendar view needs concrete staged requirements")
        requirement.__post_init__()
        if requirement.requirement_id in seen:
            raise ValueError("Duplicate calendar view requirement id")
        seen.add(requirement.requirement_id)
        if not timeline.has_initial_refresh(requirement.entity_id):
            raise RuntimeError("Calendar view needs a completed initial refresh")
        active[requirement.requirement_id] = timeline.active_now(
            requirement.entity_id, barrier.when
        )
        upcoming[requirement.requirement_id] = timeline.upcoming_starts_within(
            requirement.entity_id, barrier.when, requirement.upcoming_horizon
        )
    projection = tuple(
        (requirement_id, active[requirement_id], upcoming[requirement_id])
        for requirement_id in sorted(seen)
    )
    result = object.__new__(FrozenCalendarView)
    object.__setattr__(result, "barrier", barrier)
    object.__setattr__(result, "requirement_ids", frozenset(seen))
    object.__setattr__(result, "fingerprint", sha256(canonical_json_bytes(projection)).hexdigest())
    object.__setattr__(result, "_active", MappingProxyType(active))
    object.__setattr__(result, "_upcoming", MappingProxyType(upcoming))
    return result
