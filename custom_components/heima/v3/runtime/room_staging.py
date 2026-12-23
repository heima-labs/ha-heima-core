"""Layer-2 Room candidate inventory, resolved against an HA area snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal, cast
from unicodedata import normalize

from ..contracts.canonical_json import canonical_json_bytes
from .ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationExclusion,
    DerivationKey,
    HaInventorySnapshot,
    ReconciliationHold,
)
from .staging_error import StagingError, StagingFailure


def _identifier(value: str, label: str, path: str | None = None) -> None:
    if not value:
        raise StagingFailure("required", path, f"{label} must be nonempty")
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, f"{label} is invalid") from error


def _normalized_name(value: str, path: str | None) -> str:
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, "Presentation name is invalid") from error
    trimmed = value.strip()
    if not trimmed:
        raise StagingFailure("required", path, "Presentation name must not be empty after trimming")
    return normalize("NFC", trimmed)


def presentation_name_key(value: str, *, explicit: bool, path: str | None = "/display_name") -> str:
    nfc = _normalized_name(value, path)
    if explicit and len(nfc) > 64:
        raise StagingFailure(
            "out_of_range",
            path,
            "Explicit presentation name exceeds 64 Unicode characters",
            {"max": 64},
        )
    return nfc.casefold()


def render_effective_name(value: str) -> str:
    """Bound a current HA name after Unicode normalization for presentation."""
    presentation_name_key(value, explicit=False)
    return normalize("NFC", value.strip())[:64]


@dataclass(frozen=True, slots=True)
class Room:
    room_id: str
    ha_area_id: str
    display_name: str | None
    floor: int | None
    enclosure: Literal["interior", "exterior"] = "interior"

    def __post_init__(self) -> None:
        _identifier(self.room_id, "Room id", "/room_id")
        _identifier(self.ha_area_id, "HA area id", "/ha_area_id")
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        if self.floor is not None and type(self.floor) is not int:
            raise StagingFailure(
                "invalid_type", "/floor", "Room floor must be a non-boolean integer"
            )
        if type(self.enclosure) is not str or self.enclosure not in (
            "interior",
            "exterior",
        ):
            raise StagingFailure(
                "invalid_value",
                "/enclosure",
                "Room enclosure must be interior or exterior",
            )


def room_derivation_key(room: Room) -> DerivationKey:
    """Return the HA-area key that derives this Room."""
    return DerivationKey("ha_area", room.ha_area_id)


@dataclass(frozen=True, slots=True, init=False)
class StagedRoomInventory:
    rooms: tuple[Room, ...]
    by_id: Mapping[str, Room]
    diagnostics: tuple[StagingError, ...]

    def __init__(self) -> None:
        raise TypeError("Stage Room definitions against an HA area snapshot")

    @property
    def room_ids(self) -> frozenset[str]:
        return frozenset(self.by_id)


def derived_room_ids(
    rooms: tuple[Room, ...],
    inventory: HaInventorySnapshot,
    exclusions: tuple[DerivationExclusion, ...] = (),
) -> dict[str, str]:
    """Assign stable Room ids to the HA areas that remain derivable."""
    prior = {room.ha_area_id: room.room_id for room in rooms}
    used = {room.room_id for room in rooms} | {"outside", "casa"}
    excluded = {item.key for item in exclusions}
    assigned: dict[str, str] = {}
    for area_id, _ in inventory.areas:
        _identifier(area_id, "HA area id", "/ha_area_id")
        if DerivationKey("ha_area", area_id) in excluded:
            continue
        room_id = prior.get(area_id)
        if room_id is None:
            room_id = area_id
            suffix = 2
            while room_id in used:
                room_id = f"{area_id}_{suffix}"
                suffix += 1
            used.add(room_id)
        assigned[area_id] = room_id
    return assigned


def stage_rooms(
    rooms: tuple[Room, ...],
    *,
    inventory: HaInventorySnapshot,
    answers: tuple[DerivationAnswer, ...] = (),
    holds: tuple[ReconciliationHold, ...] = (),
    exclusions: tuple[DerivationExclusion, ...] = (),
) -> StagedRoomInventory:
    """Derive Rooms from the stored snapshot and answers, retaining active ids."""
    by_answer = {answer.key: answer.values for answer in answers}
    levels = dict(inventory.floors)
    ids: dict[str, Room] = {}
    diagnostics: list[StagingError] = []
    assigned = derived_room_ids(rooms, inventory, exclusions)
    for area_id, floor_id in inventory.areas:
        if area_id not in assigned:
            continue
        room_id = assigned[area_id]
        values = by_answer.get(DerivationKey("ha_area", area_id), {})
        default_floor = 0 if not inventory.floors else levels.get(floor_id) if floor_id else None
        display = values.get("/display_name")
        if display is not None:
            try:
                if type(display) is not str:
                    raise StagingFailure("invalid_type", "/display_name", "Room name needs text")
                presentation_name_key(display, explicit=True)
            except StagingFailure:
                diagnostics.append(
                    StagingError("layer2", "room", room_id, "/display_name", "invalid_value")
                )
                display = None
        floor = values.get("/floor", default_floor)
        if floor is not None and type(floor) is not int:
            diagnostics.append(StagingError("layer2", "room", room_id, "/floor", "invalid_value"))
            floor = default_floor
        enclosure = values.get("/enclosure", "interior")
        if enclosure not in ("interior", "exterior"):
            diagnostics.append(
                StagingError("layer2", "room", room_id, "/enclosure", "invalid_value")
            )
            enclosure = "interior"
        room = Room(
            room_id,
            area_id,
            display,
            floor,
            cast(Literal["interior", "exterior"], enclosure),
        )
        ids[room_id] = room
    _emit_held_rooms(ids, holds, {area_id for area_id, _ in inventory.areas}, diagnostics)
    names: set[str] = set()
    for room in ids.values():
        if room.display_name is not None:
            key = presentation_name_key(room.display_name, explicit=True)
            if key in names:
                raise StagingFailure(
                    "duplicate", "/display_name", "Duplicate explicit Room name"
                ).bind("layer2", "room", room.room_id)
            names.add(key)
    result = object.__new__(StagedRoomInventory)
    object.__setattr__(result, "rooms", tuple(ids[key] for key in sorted(ids)))
    object.__setattr__(result, "by_id", MappingProxyType(ids))
    object.__setattr__(result, "diagnostics", tuple(diagnostics))
    return result


def _emit_held_rooms(
    ids: dict[str, Room],
    holds: tuple[ReconciliationHold, ...],
    area_ids: set[str],
    diagnostics: list[StagingError],
) -> None:
    """Replace derived Rooms with each hold's committed definition."""
    for hold in holds:
        if hold.object_kind != "room":
            continue
        if hold.held_definition is None:
            ids.pop(hold.object_id, None)
            continue
        definition = hold.held_definition
        room = Room(
            cast(str, definition["room_id"]),
            cast(str, definition["ha_area_id"]),
            cast(str | None, definition["display_name"]),
            cast(int | None, definition["floor"]),
            cast(Literal["interior", "exterior"], definition["enclosure"]),
        )
        ids[hold.object_id] = room
        if room.ha_area_id not in area_ids:
            diagnostics.append(
                StagingError(
                    "layer2",
                    "room",
                    room.room_id,
                    "/ha_area_id",
                    "unknown_reference",
                    {"reference_kind": "ha_area"},
                )
            )
