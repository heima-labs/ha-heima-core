"""Typed restart decode of Person and declared-context Layer-2 records."""

from dataclasses import dataclass
from typing import Literal, cast

from ..contracts.timing import Window
from ..runtime.actuator_staging import ActuatorDefaults
from ..runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    DeclaredContextFactType,
    GuestStayDefaults,
)
from ..runtime.person_producers import HAPersonSource
from ..runtime.person_staging import Person
from ..runtime.registry_candidate import RegistryDefinitions
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedContextDefinitions:
    persons: tuple[Person, ...]
    person_sources: tuple[HAPersonSource, ...]
    calendar_sources: tuple[DeclaredContextCalendarSource, ...]
    guest_stay_defaults: GuestStayDefaults
    actuator_defaults: ActuatorDefaults | None


def _record(value: object, kind: str, expected_fields: frozenset[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Context archive item needs a tagged record")
    wrapper = cast(dict[str, object], value)
    if wrapper["$type"] != kind:
        raise ValueError("Context archive item has an unknown type")
    fields = wrapper["$fields"]
    if type(fields) is not dict or fields.keys() != expected_fields:
        raise ValueError("Context archive item has an unknown field set")
    return cast(dict[str, object], fields)


def _strings(value: object) -> tuple[str, ...]:
    if type(value) is not list or any(type(item) is not str for item in value):
        raise ValueError("Context archive inventory needs a string array")
    return tuple(cast(list[str], value))


def decode_layer2_context_definitions(
    archive: Layer2DefinitionArchive,
) -> DecodedContextDefinitions:
    """Rebuild declarations; current HA snapshots decide staging validity."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Context restart decode needs a Layer-2 archive")
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or root.keys() != {"$type", "$fields"}:
        raise ValueError("Context archive has an unknown definition wrapper")
    if root["$type"] != f"{RegistryDefinitions.__module__}.{RegistryDefinitions.__qualname__}":
        raise ValueError("Context archive has an unknown definition type")
    inventories = root["$fields"]
    if type(inventories) is not dict:
        raise ValueError("Context archive has no definition inventories")
    for name in ("persons", "declared_context_sources"):
        if name not in inventories or type(inventories[name]) is not list:
            raise ValueError("Context archive has an invalid inventory")
    persons = tuple(
        Person(
            ha_person_id=cast(str, row["ha_person_id"]),
            household_role=cast(Literal["resident", "guest"], row["household_role"]),
            ha_user_id=cast(str | None, row["ha_user_id"]),
        )
        for item in inventories["persons"]
        for row in (
            _record(
                item,
                f"{Person.__module__}.{Person.__qualname__}",
                frozenset({"ha_person_id", "household_role", "ha_user_id"}),
            ),
        )
    )
    person_sources = tuple(
        HAPersonSource(
            cast(str, row["ha_person_id"]),
            cast(str, row["entity_id"]),
            cast(int, row["device_tracker_count"]),
        )
        for item in inventories.get("person_sources", ())
        for row in (
            _record(
                item,
                f"{HAPersonSource.__module__}.{HAPersonSource.__qualname__}",
                frozenset({"ha_person_id", "entity_id", "device_tracker_count"}),
            ),
        )
    )
    if "person_sources" in inventories and tuple(
        source.ha_person_id for source in person_sources
    ) != tuple(person.ha_person_id for person in persons):
        raise ValueError("Context archive Person sources must match Person order")
    sources = tuple(
        DeclaredContextCalendarSource(
            fact_type=cast(DeclaredContextFactType, row["fact_type"]),
            calendar_entity_ids=_strings(row["calendar_entity_ids"]),
            keywords=_strings(row["keywords"]),
        )
        for item in inventories["declared_context_sources"]
        for row in (
            _record(
                item,
                f"{DeclaredContextCalendarSource.__module__}.{DeclaredContextCalendarSource.__qualname__}",
                frozenset({"fact_type", "calendar_entity_ids", "keywords"}),
            ),
        )
    )
    if "guest_stay_defaults" not in inventories:
        raise ValueError("Context archive has no guest defaults")
    default_fields = _record(
        inventories["guest_stay_defaults"],
        f"{GuestStayDefaults.__module__}.{GuestStayDefaults.__qualname__}",
        frozenset({"guest_room_ids"}),
    )
    defaults = GuestStayDefaults(_strings(default_fields["guest_room_ids"]))
    actuator_fields = inventories.get("actuator_defaults")
    if actuator_fields is None:
        actuator_defaults = None
    else:
        row = _record(
            actuator_fields,
            f"{ActuatorDefaults.__module__}.{ActuatorDefaults.__qualname__}",
            frozenset({"hold_duration"}),
        )
        window = _record(
            row["hold_duration"],
            f"{Window.__module__}.{Window.__qualname__}",
            frozenset({"seconds"}),
        )
        actuator_defaults = ActuatorDefaults(Window(cast(float, window["seconds"])))
    return DecodedContextDefinitions(persons, person_sources, sources, defaults, actuator_defaults)
