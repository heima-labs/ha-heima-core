"""Candidate calendar sources and guest-room defaults for declared context."""

from collections.abc import Mapping
from dataclasses import dataclass
from re import fullmatch
from types import MappingProxyType
from typing import Literal

from ..contracts.calendar_views import CalendarViewRequirement
from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.timing import Window
from .calendar_interpretation import KeywordClassifier, stage_keyword_classifier
from .room_staging import StagedRoomInventory

type DeclaredContextFactType = Literal["household.guest_stay", "household.planned_absence"]


def declared_context_value_contracts() -> Mapping[tuple[str, Location], FactValueContract]:
    """Core registration for the two closed household-context schemas."""
    house = Location("casa")
    return MappingProxyType(
        {
            ("household.guest_stay", house): FactValueContract(
                "structured", schema_id="household.guest_stay.v1"
            ),
            ("household.planned_absence", house): FactValueContract(
                "structured", schema_id="household.planned_absence.v1"
            ),
        }
    )


@dataclass(frozen=True, slots=True)
class DeclaredContextCalendarSource:
    fact_type: DeclaredContextFactType
    calendar_entity_ids: tuple[str, ...]
    keywords: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.fact_type) is not str or self.fact_type not in (
            "household.guest_stay",
            "household.planned_absence",
        ):
            raise ValueError("Unknown declared-context fact type")
        if type(self.calendar_entity_ids) is not tuple or not self.calendar_entity_ids:
            raise ValueError("Declared context needs nonempty calendar ids")
        for entity_id in self.calendar_entity_ids:
            if type(entity_id) is not str or fullmatch(r"calendar\.[a-z0-9_]+", entity_id) is None:
                raise ValueError("Declared context needs canonical calendar entities")
        if self.calendar_entity_ids != tuple(sorted(set(self.calendar_entity_ids))):
            raise ValueError("Declared-context calendars need canonical unique order")
        if type(self.keywords) is not tuple or not self.keywords:
            raise ValueError("Declared context needs nonempty keywords")
        stage_keyword_classifier({self.category: list(self.keywords)}, [self.category])

    @property
    def category(self) -> Literal["guest_stay", "planned_absence"]:
        return "guest_stay" if self.fact_type == "household.guest_stay" else "planned_absence"


@dataclass(frozen=True, slots=True)
class GuestStayDefaults:
    guest_room_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.guest_room_ids) is not tuple:
            raise TypeError("Guest room defaults require an immutable tuple")
        if any(type(room_id) is not str or not room_id for room_id in self.guest_room_ids):
            raise ValueError("Guest room defaults need nonempty room ids")
        if self.guest_room_ids != tuple(sorted(set(self.guest_room_ids))):
            raise ValueError("Guest room defaults require canonical unique order")
        canonical_json_bytes(self.guest_room_ids)


@dataclass(frozen=True, slots=True, init=False)
class StagedDeclaredContext:
    rooms: StagedRoomInventory
    sources: tuple[DeclaredContextCalendarSource, ...]
    by_fact_type: Mapping[str, DeclaredContextCalendarSource]
    classifiers: Mapping[str, KeywordClassifier]
    calendar_requirements: tuple[CalendarViewRequirement, ...]
    defaults: GuestStayDefaults

    def __init__(self) -> None:
        raise TypeError("Stage declared context before composition")


def stage_declared_context(
    sources: tuple[DeclaredContextCalendarSource, ...],
    defaults: GuestStayDefaults,
    *,
    rooms: StagedRoomInventory,
    ha_calendar_ids: frozenset[str],
) -> StagedDeclaredContext:
    """Validate calendar/room references; no live calendar reads occur here."""
    if type(sources) is not tuple or type(defaults) is not GuestStayDefaults:
        raise TypeError("Declared context needs immutable sources and defaults")
    if type(rooms) is not StagedRoomInventory or type(ha_calendar_ids) is not frozenset:
        raise TypeError("Declared context needs staged Rooms and HA calendar snapshot")
    if any(
        type(entity_id) is not str or fullmatch(r"calendar\.[a-z0-9_]+", entity_id) is None
        for entity_id in ha_calendar_ids
    ):
        raise ValueError("HA calendar snapshot needs canonical calendar entities")
    defaults.__post_init__()
    if not set(defaults.guest_room_ids) <= rooms.room_ids:
        raise ValueError("Guest room default refers to an unknown Room")
    by_fact: dict[str, DeclaredContextCalendarSource] = {}
    classifiers: dict[str, KeywordClassifier] = {}
    requirements: list[CalendarViewRequirement] = []
    for source in sources:
        if type(source) is not DeclaredContextCalendarSource:
            raise TypeError("Declared context needs concrete calendar sources")
        source.__post_init__()
        if source.fact_type in by_fact:
            raise ValueError("Duplicate declared-context source for one fact")
        if not set(source.calendar_entity_ids) <= ha_calendar_ids:
            raise ValueError("Declared context refers to an unknown HA calendar")
        by_fact[source.fact_type] = source
        classifiers[source.fact_type] = stage_keyword_classifier(
            {source.category: list(source.keywords)}, [source.category]
        )
        horizon = Window(3600 if source.category == "guest_stay" else 14 * 86400)
        for entity_id in source.calendar_entity_ids:
            requirements.append(
                CalendarViewRequirement(
                    f"layer2.declared_context.{source.category}.{entity_id}",
                    entity_id,
                    horizon,
                )
            )
    result = object.__new__(StagedDeclaredContext)
    object.__setattr__(result, "rooms", rooms)
    object.__setattr__(result, "sources", sources)
    object.__setattr__(result, "by_fact_type", MappingProxyType(by_fact))
    object.__setattr__(result, "classifiers", MappingProxyType(classifiers))
    object.__setattr__(
        result,
        "calendar_requirements",
        tuple(sorted(requirements, key=lambda item: item.requirement_id)),
    )
    object.__setattr__(result, "defaults", defaults)
    return result
