"""Layer-2 Room candidate inventory, resolved against an HA area snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal
from unicodedata import normalize

from ..contracts.canonical_json import canonical_json_bytes
from .staging_error import StagingFailure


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
    ha_area_id: str | None
    display_name: str | None
    floor: int
    enclosure: Literal["interior", "exterior"] = "interior"

    def __post_init__(self) -> None:
        _identifier(self.room_id, "Room id", "/room_id")
        if self.ha_area_id is not None:
            _identifier(self.ha_area_id, "HA area id", "/ha_area_id")
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        elif self.ha_area_id is None:
            raise StagingFailure(
                "required", "/display_name", "Room without an HA area needs an explicit name"
            )
        if type(self.floor) is not int:
            raise StagingFailure(
                "invalid_type", "/floor", "Room floor must be a non-boolean integer"
            )
        if type(self.enclosure) is not str or self.enclosure not in ("interior", "exterior"):
            raise StagingFailure(
                "invalid_value", "/enclosure", "Room enclosure must be interior or exterior"
            )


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
    if not isinstance(ha_area_names, Mapping):
        raise StagingFailure("invalid_type", None, "HA area snapshot must be a mapping")
    for snapshot_area_id, snapshot_name in ha_area_names.items():
        _identifier(snapshot_area_id, "HA area id")
        _normalized_name(snapshot_name, None)
    ids: dict[str, Room] = {}
    areas: set[str] = set()
    names: set[str] = set()
    for room in rooms:
        try:
            room.__post_init__()
        except StagingFailure as failure:
            raise failure.bind("layer2", "room", room.room_id) from failure
        if room.room_id in ids:
            raise StagingFailure("duplicate", "/room_id", "Duplicate Room id").bind(
                "layer2", "room", room.room_id
            )
        area_id = room.ha_area_id
        if area_id is not None:
            if area_id not in ha_area_names:
                raise StagingFailure(
                    "unknown_reference",
                    "/ha_area_id",
                    "Room HA area is absent from staging snapshot",
                    {"reference_kind": "ha_area"},
                ).bind("layer2", "room", room.room_id)
            if area_id in areas:
                raise StagingFailure("duplicate", "/ha_area_id", "Duplicate Room HA area").bind(
                    "layer2", "room", room.room_id
                )
            areas.add(area_id)
        display = room.display_name
        if display is None:
            assert area_id is not None
            display = ha_area_names[area_id]
        name_key = _normalized_name(display, None).casefold()
        if name_key in names:
            raise StagingFailure(
                "duplicate",
                "/display_name" if room.display_name is not None else None,
                "Duplicate effective Room name",
            ).bind("layer2", "room", room.room_id)
        names.add(name_key)
        ids[room.room_id] = room
    result = object.__new__(StagedRoomInventory)
    object.__setattr__(result, "rooms", rooms)
    object.__setattr__(result, "by_id", MappingProxyType(ids))
    return result
