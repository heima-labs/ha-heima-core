"""Typed restart decode of the spatial portion of one Layer-2 archive."""

from dataclasses import dataclass, fields
from typing import Literal, cast

from ..runtime.registry_candidate import RegistryDefinitions
from ..runtime.room_staging import Room
from ..runtime.topology_staging import CompassOrientation, Opening, OpeningType
from ..runtime.zone_staging import Zone, ZoneRole, ZoneRoleBinding
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedSpatialDefinitions:
    rooms: tuple[Room, ...]
    zones: tuple[Zone, ...]
    zone_roles: tuple[ZoneRoleBinding, ...]
    openings: tuple[Opening, ...]


def _record(
    value: object, expected: type[Room] | type[Zone] | type[ZoneRoleBinding] | type[Opening]
) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Spatial archive item needs a tagged record")
    wrapper = cast(dict[str, object], value)
    tag = f"{expected.__module__}.{expected.__qualname__}"
    if wrapper["$type"] != tag:
        raise ValueError("Spatial archive item has an unknown type")
    raw_fields = wrapper["$fields"]
    required = {field.name for field in fields(expected)}
    if type(raw_fields) is not dict or raw_fields.keys() != required:
        raise ValueError("Spatial archive item has an unknown field set")
    return cast(dict[str, object], raw_fields)


def _members(value: object) -> frozenset[str]:
    if type(value) is not dict or value.keys() != {"$set"}:
        raise ValueError("Zone archive membership needs a tagged set")
    raw = cast(dict[str, object], value)["$set"]
    if type(raw) is not list or any(type(item) is not str for item in raw):
        raise ValueError("Zone archive membership needs string ids")
    members = cast(list[str], raw)
    if members != sorted(set(members)):
        raise ValueError("Zone archive membership needs canonical unique ids")
    return frozenset(members)


def decode_layer2_spatial_definitions(
    archive: Layer2DefinitionArchive,
) -> DecodedSpatialDefinitions:
    """Rebuild typed declarations; fresh HA snapshots validate them later."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Spatial restart decode needs a Layer-2 archive")
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or root.keys() != {"$type", "$fields"}:
        raise ValueError("Spatial archive has an unknown definition wrapper")
    if root["$type"] != f"{RegistryDefinitions.__module__}.{RegistryDefinitions.__qualname__}":
        raise ValueError("Spatial archive has an unknown definition type")
    inventories = root["$fields"]
    if type(inventories) is not dict:
        raise ValueError("Spatial archive has no definition inventories")
    for name in ("rooms", "zones", "zone_roles", "openings"):
        if name not in inventories or type(inventories[name]) is not list:
            raise ValueError("Spatial archive has an invalid inventory")
    rooms = tuple(
        Room(
            room_id=cast(str, row["room_id"]),
            ha_area_id=cast(str | None, row["ha_area_id"]),
            display_name=cast(str | None, row["display_name"]),
            floor=cast(int, row["floor"]),
            enclosure=cast(Literal["interior", "exterior"], row["enclosure"]),
        )
        for item in inventories["rooms"]
        for row in (_record(item, Room),)
    )
    zones = tuple(
        Zone(
            zone_id=cast(str, item_fields["zone_id"]),
            display_name=cast(str, item_fields["display_name"]),
            room_ids=_members(item_fields["room_ids"]),
        )
        for item in inventories["zones"]
        for item_fields in (_record(item, Zone),)
    )
    roles = tuple(
        ZoneRoleBinding(cast(ZoneRole, row["role"]), cast(str, row["zone_id"]))
        for item in inventories["zone_roles"]
        for row in (_record(item, ZoneRoleBinding),)
    )
    openings = tuple(
        Opening(
            opening_id=cast(str, row["opening_id"]),
            room_id=cast(str, row["room_id"]),
            type=cast(OpeningType, row["type"]),
            orientation=cast(CompassOrientation | None, row["orientation"]),
            other_side=cast(str, row["other_side"]),
            display_name=cast(str | None, row["display_name"]),
        )
        for item in inventories["openings"]
        for row in (_record(item, Opening),)
    )
    return DecodedSpatialDefinitions(rooms, zones, roles, openings)
