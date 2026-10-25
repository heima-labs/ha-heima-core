"""Pure guest-stay fact decision from frozen calendars and panel declarations."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from .declared_context_staging import StagedDeclaredContext
from .frozen_calendar_view import FrozenCalendarView

type DeclaredFactType = Literal["household.guest_stay", "household.planned_absence"]


@dataclass(frozen=True, slots=True)
class HouseholdDeclaration:
    declaration_id: str
    fact_type: DeclaredFactType
    start: EvidenceInstant
    end: EvidenceInstant | None
    guest_room_ids: tuple[str, ...]
    declared_by: str
    revision: int

    def __post_init__(self) -> None:
        for value in (self.declaration_id, self.declared_by):
            if type(value) is not str or not value:
                raise ValueError("Household declaration needs stable actor and id")
            canonical_json_bytes(value)
        if type(self.fact_type) is not str or self.fact_type not in (
            "household.guest_stay",
            "household.planned_absence",
        ):
            raise ValueError("Household declaration has an unknown fact type")
        parse_instant(self.start)
        if self.end is not None:
            parse_instant(self.end)
            if self.end <= self.start:
                raise ValueError("Household declaration end must follow start")
        if self.fact_type == "household.planned_absence" and self.end is None:
            raise ValueError("Planned absence declaration needs an end")
        if type(self.guest_room_ids) is not tuple or any(
            type(room_id) is not str or not room_id for room_id in self.guest_room_ids
        ):
            raise ValueError("Household declaration needs immutable room ids")
        if self.guest_room_ids != tuple(sorted(set(self.guest_room_ids))):
            raise ValueError("Household declaration rooms need canonical unique order")
        if self.fact_type == "household.planned_absence" and self.guest_room_ids:
            raise ValueError("Planned absence declaration has no guest rooms")
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError("Household declaration needs a nonnegative revision")


@dataclass(frozen=True, slots=True)
class GuestStayValue:
    active: bool
    guest_room_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.active) is not bool:
            raise TypeError("Guest stay active must be boolean")
        ids = self.guest_room_ids
        if type(ids) is not tuple or any(type(item) is not str or not item for item in ids):
            raise TypeError("Guest stay rooms must be a tuple of room ids")
        if ids != tuple(sorted(set(ids))):
            raise ValueError("Guest stay rooms require canonical unique order")
        canonical_json_bytes(ids)


@dataclass(frozen=True, slots=True)
class GuestStayEvaluation:
    available: bool
    value: GuestStayValue | None


def evaluate_guest_stay(
    staged: StagedDeclaredContext,
    calendar: FrozenCalendarView,
    declarations: tuple[HouseholdDeclaration, ...],
) -> GuestStayEvaluation:
    """A panel stay can establish presence despite failed calendar sources."""
    if type(staged) is not StagedDeclaredContext or type(calendar) is not FrozenCalendarView:
        raise TypeError("Guest stay needs staged context and a frozen calendar view")
    if type(declarations) is not tuple:
        raise TypeError("Guest stay needs immutable panel declarations")
    now = calendar.barrier.when
    panel_active = False
    rooms: set[str] = set()
    for declaration in declarations:
        if type(declaration) is not HouseholdDeclaration:
            raise TypeError("Guest stay needs concrete panel declarations")
        declaration.__post_init__()
        if declaration.fact_type != "household.guest_stay":
            continue
        if declaration.start <= now and (declaration.end is None or now < declaration.end):
            panel_active = True
            rooms.update(set(declaration.guest_room_ids) & staged.rooms.room_ids)
    failed = False
    calendar_active = False
    source = staged.by_fact_type.get("household.guest_stay")
    if source is not None:
        classifier = staged.classifiers[source.fact_type]
        for entity_id in source.calendar_entity_ids:
            requirement_id = f"layer2.declared_context.guest_stay.{entity_id}"
            read = calendar.active(requirement_id)
            if read.status == "failed":
                failed = True
                continue
            if classifier.classify(tuple(window.summary for window in read.windows)) is not None:
                calendar_active = True
                rooms.update(staged.defaults.guest_room_ids)
    if failed and not panel_active:
        return GuestStayEvaluation(False, None)
    active = panel_active or calendar_active
    return GuestStayEvaluation(True, GuestStayValue(active, tuple(sorted(rooms)) if active else ()))
