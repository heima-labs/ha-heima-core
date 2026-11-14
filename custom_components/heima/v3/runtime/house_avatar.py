"""House avatar selection from committed casa facts (Layer 8 §5.5, CA4-189)."""

from collections.abc import Mapping
from datetime import date
from typing import Literal

from ..contracts.house_facts import HouseFact
from .guest_stay import GuestStayValue
from .planned_absence import PlannedAbsenceValue

type AvatarState = Literal["vacation", "away", "guest", "sleeping", "working", "relax", "home"]
type Season = Literal["spring", "summer", "autumn", "winter"]

AVATAR_FACT_TYPES = (
    "household.planned_absence",
    "presence",
    "household.guest_stay",
    "activity.sleeping",
    "activity.working",
    "activity.relax",
)
_SEASONS: tuple[Season, ...] = ("winter", "spring", "summer", "autumn")
_ACTIVITIES: tuple[AvatarState, ...] = ("sleeping", "working", "relax")


def select_avatar_state(facts: Mapping[str, HouseFact | None]) -> AvatarState:
    """First available entry of the fixed precedence; absent or unavailable facts pass."""

    def value(fact_type: str) -> object:
        fact = facts.get(fact_type)
        return None if fact is None or not fact.how.available else fact.value

    absence = value("household.planned_absence")
    if isinstance(absence, PlannedAbsenceValue) and absence.active:
        return "vacation"
    if value("presence") == "away":
        return "away"
    guest = value("household.guest_stay")
    if isinstance(guest, GuestStayValue) and guest.active:
        return "guest"
    for state in _ACTIVITIES:
        if value("activity." + state) is True:
            return state
    return "home"


def meteorological_season(local_date: date, latitude: float) -> Season:
    """Meteorological season of the local date, shifted six months south of the equator."""
    index = local_date.month % 12 // 3
    return _SEASONS[(index + 2) % 4 if latitude < 0 else index]
