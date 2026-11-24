"""Pure on-demand configuration suggestions over a frozen HA snapshot."""

from dataclasses import dataclass
from typing import Literal

from .layer2_definition_json import encode_layer2_definition
from .object_definition_fingerprint import object_definition_fingerprint
from .person_staging import Person
from .room_staging import Room
from .suggestion_snapshot import FloorSnapshot, SuggestionHASnapshot
from .zone_staging import Zone

type SuggestionSource = Literal["ha_area", "ha_label", "floor", "person_user"]


@dataclass(frozen=True, slots=True)
class SuggestionKey:
    source: SuggestionSource
    source_id: str


@dataclass(frozen=True, slots=True)
class SuggestionGeneration:
    rooms: tuple[Room, ...] = ()
    zones: tuple[Zone, ...] = ()
    persons: tuple[Person, ...] = ()


@dataclass(frozen=True, slots=True)
class ConfigurationSuggestion:
    key: SuggestionKey
    object_kind: Literal["room", "zone", "person"]
    definition: dict[str, object]
    required_decisions: tuple[str, ...]
    operation: Literal["add", "replace"] = "add"
    expected_fingerprint: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "key": {"source": self.key.source, "source_id": self.key.source_id},
            "object_kind": self.object_kind,
            "definition": self.definition,
            "required_decisions": list(self.required_decisions),
            "operation": self.operation,
            "expected_fingerprint": self.expected_fingerprint,
        }


def _next_id(base: str, taken: set[str]) -> str:
    if base not in taken:
        taken.add(base)
        return base
    suffix = 2
    while f"{base}_{suffix}" in taken:
        suffix += 1
    candidate = f"{base}_{suffix}"
    taken.add(candidate)
    return candidate


def compute_configuration_suggestions(
    generation: SuggestionGeneration, snapshot: SuggestionHASnapshot
) -> tuple[ConfigurationSuggestion, ...]:
    """Derive only the SUG-1 sources; never mutate a generation or HA snapshot."""
    result: list[ConfigurationSuggestion] = []
    floors_by_id: dict[str | None, FloorSnapshot] = {
        floor.floor_id: floor for floor in snapshot.floors
    }
    floor_names = {floor.level: floor.name for floor in snapshot.floors if floor.level is not None}
    linked_areas = {room.ha_area_id for room in generation.rooms if room.ha_area_id is not None}
    room_ids = {room.room_id for room in generation.rooms}
    zone_ids = {zone.zone_id for zone in generation.zones}
    zone_memberships = {zone.room_ids for zone in generation.zones}

    for area in sorted(snapshot.areas, key=lambda item: item.area_id):
        if area.area_id in linked_areas:
            continue
        floor = floors_by_id.get(area.floor_id)
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("ha_area", area.area_id),
                "room",
                {
                    "room_id": _next_id(area.area_id, room_ids),
                    "ha_area_id": area.area_id,
                    "display_name": area.name,
                    "floor": None if floor is None else floor.level,
                    "enclosure": None,
                },
                ("/enclosure",)
                if floor is not None and floor.level is not None
                else ("/floor", "/enclosure"),
            )
        )

    rooms_by_area = {room.ha_area_id: room.room_id for room in generation.rooms}
    for label in sorted(snapshot.labels, key=lambda item: item.label_id):
        members = frozenset(
            rooms_by_area[area.area_id]
            for area in snapshot.areas
            if label.label_id in area.labels and area.area_id in rooms_by_area
        )
        if not members or members in zone_memberships:
            continue
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("ha_label", label.label_id),
                "zone",
                {
                    "zone_id": _next_id(label.label_id, zone_ids),
                    "display_name": label.name,
                    "room_ids": sorted(members),
                },
                (),
            )
        )

    rooms_by_floor: dict[int, set[str]] = {}
    for room in generation.rooms:
        rooms_by_floor.setdefault(room.floor, set()).add(room.room_id)
    for level, floor_members in sorted(rooms_by_floor.items()):
        if len(floor_members) < 2:
            continue
        name = floor_names.get(level)
        if frozenset(floor_members) in zone_memberships:
            continue
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("floor", str(level)),
                "zone",
                {
                    "zone_id": _next_id(f"floor_{level}", zone_ids),
                    "display_name": name,
                    "room_ids": sorted(floor_members),
                },
                () if name is not None else ("/display_name",),
            )
        )

    ha_persons = {person.person_id: person for person in snapshot.persons}
    for person in generation.persons:
        ha_person = ha_persons.get(person.ha_person_id)
        if ha_person is None or ha_person.linked_user_id is None:
            continue
        if person.ha_user_id == ha_person.linked_user_id:
            continue
        definition = encode_layer2_definition("person", person)
        definition["ha_user_id"] = ha_person.linked_user_id
        result.append(
            ConfigurationSuggestion(
                SuggestionKey("person_user", person.ha_person_id),
                "person",
                definition,
                (),
                "replace",
                object_definition_fingerprint("person", person),
            )
        )
    return tuple(sorted(result, key=lambda item: (item.key.source, item.key.source_id)))
