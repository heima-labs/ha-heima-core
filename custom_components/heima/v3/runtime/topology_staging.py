"""Layer-1 Topology candidate derived from Openings and staged Rooms."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from .opening_presentation import (
    SHIPPED_OPENING_LOCALES,
    opening_composed_collision_key,
    render_opening_name,
)
from .room_staging import StagedRoomInventory, presentation_name_key
from .staging_error import StagingFailure

type OpeningType = Literal["door", "window", "door_window", "passage"]
type CompassOrientation = Literal[
    "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"
]
_PASSABLE = frozenset({"door", "door_window", "passage"})
_WINDOW_BEARING = frozenset({"window", "door_window"})
_ORIENTATIONS = frozenset(
    {"north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"}
)


def _identifier(value: str, label: str) -> None:
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class Opening:
    opening_id: str
    room_id: str
    type: OpeningType
    orientation: CompassOrientation | None = None
    other_side: str = "outside"
    display_name: str | None = None

    def __post_init__(self) -> None:
        _identifier(self.opening_id, "Opening id")
        _identifier(self.room_id, "Opening owner room")
        _identifier(self.other_side, "Opening other side")
        if type(self.type) is not str or self.type not in (
            "door",
            "window",
            "door_window",
            "passage",
        ):
            raise ValueError("Unknown Opening type")
        if self.orientation is not None and (
            type(self.orientation) is not str or self.orientation not in _ORIENTATIONS
        ):
            raise ValueError("Unknown Opening orientation")
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)


@dataclass(frozen=True, slots=True)
class ResolvedConnection:
    room_a: str
    room_b: str
    opening_id: str


@dataclass(frozen=True, slots=True, init=False)
class StagedTopology:
    rooms: StagedRoomInventory
    openings: tuple[Opening, ...]
    connections: tuple[ResolvedConnection, ...]
    by_opening_id: Mapping[str, Opening]
    exposure_by_room: Mapping[str, tuple[str, ...]]
    enclosure_by_room: Mapping[str, Literal["interior", "exterior"]]
    floor_by_room: Mapping[str, int]

    def __init__(self) -> None:
        raise TypeError("Build Topology against staged Rooms")

    def opening_faces_exterior(self, opening_id: str) -> bool:
        opening = self.by_opening_id[opening_id]
        return (
            self.enclosure_by_room[opening.room_id] == "exterior"
            or opening.other_side == "outside"
            or self.enclosure_by_room[opening.other_side] == "exterior"
        )


def stage_topology(openings: tuple[Opening, ...], *, rooms: StagedRoomInventory) -> StagedTopology:
    """Derive all views; no connection or view is independently authored."""
    enclosure = {room.room_id: room.enclosure for room in rooms.rooms}
    floors = {room.room_id: room.floor for room in rooms.rooms if room.floor is not None}
    by_id: dict[str, Opening] = {}
    explicit_names: set[tuple[str, str]] = set()
    composed_name_refs: set[tuple[str, str, str]] = set()
    connections: list[ResolvedConnection] = []
    exposure: dict[str, set[str]] = {room_id: set() for room_id in rooms.room_ids}
    for opening in openings:
        opening.__post_init__()
        if opening.opening_id in by_id:
            raise ValueError("Duplicate Opening id")
        if opening.room_id not in enclosure:
            raise StagingFailure(
                "unknown_reference",
                "/room_id",
                "Opening owner Room is unregistered",
                {"reference_kind": "room"},
            ).bind("layer2", "opening", opening.opening_id)
        if opening.room_id not in floors:
            raise StagingFailure("invalid_value", "/room_id", "floor to indicate").bind(
                "layer2", "opening", opening.opening_id
            )
        if opening.display_name is not None:
            name_key = (
                opening.room_id,
                presentation_name_key(opening.display_name, explicit=True),
            )
            if name_key in explicit_names:
                raise ValueError("Duplicate Opening display name within owner Room")
            explicit_names.add(name_key)
        else:
            for locale in SHIPPED_OPENING_LOCALES:
                # The Room component is its stable id, including when HA renames its area.
                prefix, room_id = opening_composed_collision_key(opening, locale)
                name_ref = (locale, prefix, room_id)
                if name_ref in composed_name_refs:
                    raise ValueError("Duplicate composed Opening name within owner Room")
                composed_name_refs.add(name_ref)
        other = opening.other_side
        if other != "outside" and other not in enclosure:
            raise StagingFailure(
                "unknown_reference",
                "/other_side",
                "Opening other-side Room is unregistered",
                {"reference_kind": "room"},
            ).bind("layer2", "opening", opening.opening_id)
        if other != "outside" and other not in floors:
            raise StagingFailure("invalid_value", "/other_side", "floor to indicate").bind(
                "layer2", "opening", opening.opening_id
            )
        if opening.type == "passage" and (
            other == "outside"
            or enclosure[opening.room_id] != "interior"
            or enclosure[other] != "interior"
            or opening.orientation is not None
        ):
            raise ValueError("Passage requires two interior Rooms and no orientation")
        if (
            other != "outside"
            and floors[opening.room_id] != floors[other]
            and opening.type in ("window", "door_window")
        ):
            raise StagingFailure(
                "invalid_value",
                "/type",
                "Between-floor Opening must be a door or passage",
                {"reference_kind": "room"},
            ).bind("layer2", "opening", opening.opening_id)
        if opening.type in _PASSABLE:
            connections.append(ResolvedConnection(opening.room_id, other, opening.opening_id))
        exterior = (
            enclosure[opening.room_id] == "exterior"
            or other == "outside"
            or enclosure[other] == "exterior"
        )
        if opening.type in _WINDOW_BEARING and exterior and opening.orientation is not None:
            exposure[opening.room_id].add(opening.orientation)
        by_id[opening.opening_id] = opening
    for opening in by_id.values():
        if opening.display_name is not None:
            continue
        room = rooms.by_id[opening.room_id]
        if room.display_name is None:
            continue  # A live HA area name is outside staging collision checks.
        for locale in SHIPPED_OPENING_LOCALES:
            rendered = render_opening_name(opening, rooms, locale=locale, live_area_names={})
            if (opening.room_id, presentation_name_key(rendered, explicit=False)) in explicit_names:
                raise ValueError("Explicit Opening name collides with composed name")
    result = object.__new__(StagedTopology)
    object.__setattr__(result, "rooms", rooms)
    object.__setattr__(result, "openings", tuple(sorted(openings, key=lambda o: o.opening_id)))
    object.__setattr__(
        result, "connections", tuple(sorted(connections, key=lambda c: c.opening_id))
    )
    object.__setattr__(result, "by_opening_id", MappingProxyType(by_id))
    object.__setattr__(
        result,
        "exposure_by_room",
        MappingProxyType({k: tuple(sorted(v)) for k, v in exposure.items()}),
    )
    object.__setattr__(result, "enclosure_by_room", MappingProxyType(enclosure))
    object.__setattr__(result, "floor_by_room", MappingProxyType(floors))
    return result
