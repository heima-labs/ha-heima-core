"""Layer-2 Room candidate inventory, resolved against an HA area snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal
from unicodedata import normalize

from ..contracts.canonical_json import canonical_json_bytes


def _identifier(value: str, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


def presentation_name_key(value: str, *, explicit: bool) -> str:
    if type(value) is not str:
        raise TypeError("Presentation name must be a primitive string")
    canonical_json_bytes(value)
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Presentation name must not be empty after trimming")
    nfc = normalize("NFC", trimmed)
    if explicit and len(nfc) > 64:
        raise ValueError("Explicit presentation name exceeds 64 Unicode characters")
    return nfc.casefold()


def render_effective_name(value: str) -> str:
    """Bound a current HA name after Unicode normalization for presentation."""
    presentation_name_key(value, explicit=False)
    return normalize("NFC", value.strip())[:64]


@dataclass(frozen=True, slots=True)
class Room:
    room_id: str
    ha_area_id: str | None
    display_name: str | None
    floor: int
    enclosure: Literal["interior", "exterior"] = "interior"

    def __post_init__(self) -> None:
        _identifier(self.room_id, "Room id")
        if self.ha_area_id is not None:
            _identifier(self.ha_area_id, "HA area id")
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        elif self.ha_area_id is None:
            raise ValueError("Room without an HA area needs an explicit name")
        if type(self.floor) is not int:
            raise TypeError("Room floor must be a non-boolean integer")
        if type(self.enclosure) is not str or self.enclosure not in ("interior", "exterior"):
            raise ValueError("Room enclosure must be interior or exterior")


@dataclass(frozen=True, slots=True, init=False)
class StagedRoomInventory:
    rooms: tuple[Room, ...]
    by_id: Mapping[str, Room]

    def __init__(self) -> None:
        raise TypeError("Stage Room definitions against an HA area snapshot")

    @property
    def room_ids(self) -> frozenset[str]:
        return frozenset(self.by_id)


def stage_rooms(
    rooms: tuple[Room, ...], *, ha_area_names: Mapping[str, str]
) -> StagedRoomInventory:
    """Validate one immutable candidate without consulting live HA later."""
    if type(rooms) is not tuple:
        raise TypeError("Room candidate inventory must be a tuple")
    if not isinstance(ha_area_names, Mapping):
        raise TypeError("HA area snapshot must be a mapping")
    for snapshot_area_id, snapshot_name in ha_area_names.items():
        _identifier(snapshot_area_id, "HA area id")
        presentation_name_key(snapshot_name, explicit=False)
    ids: dict[str, Room] = {}
    areas: set[str] = set()
    names: set[str] = set()
    for room in rooms:
        if type(room) is not Room:
            raise TypeError("Room inventory requires concrete Room records")
        room.__post_init__()
        if room.room_id in ids:
            raise ValueError("Duplicate Room id")
        area_id = room.ha_area_id
        if area_id is not None:
            if area_id not in ha_area_names:
                raise ValueError("Room HA area is absent from staging snapshot")
            if area_id in areas:
                raise ValueError("Duplicate Room HA area")
            areas.add(area_id)
        display = room.display_name
        if display is None:
            assert area_id is not None
            display = ha_area_names[area_id]
        name_key = presentation_name_key(display, explicit=room.display_name is not None)
        if name_key in names:
            raise ValueError("Duplicate effective Room name")
        names.add(name_key)
        ids[room.room_id] = room
    result = object.__new__(StagedRoomInventory)
    object.__setattr__(result, "rooms", rooms)
    object.__setattr__(result, "by_id", MappingProxyType(ids))
    return result
