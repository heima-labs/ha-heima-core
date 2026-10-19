"""Immutable Layer-1 Zone and role candidates resolved against staged Rooms."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from .room_staging import StagedRoomInventory, presentation_name_key

type ZoneRole = Literal["thermal_envelope", "security_perimeter"]


def _identifier(value: object, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class Zone:
    zone_id: str
    display_name: str
    room_ids: frozenset[str]

    def __post_init__(self) -> None:
        _identifier(self.zone_id, "Zone id")
        presentation_name_key(self.display_name, explicit=True)
        if type(self.room_ids) is not frozenset or not self.room_ids:
            raise ValueError("Zone membership must be a nonempty frozenset")
        for room_id in self.room_ids:
            _identifier(room_id, "Zone room id")


@dataclass(frozen=True, slots=True)
class ZoneRoleBinding:
    role: ZoneRole
    zone_id: str

    def __post_init__(self) -> None:
        if type(self.role) is not str or self.role not in (
            "thermal_envelope",
            "security_perimeter",
        ):
            raise ValueError("Unknown Zone role")
        _identifier(self.zone_id, "Role Zone id")


@dataclass(frozen=True, slots=True, init=False)
class StagedZoneInventory:
    rooms: StagedRoomInventory
    zones: tuple[Zone, ...]
    roles: tuple[ZoneRoleBinding, ...]
    by_id: Mapping[str, Zone]
    thermal_envelope_room_ids: frozenset[str]

    def __init__(self) -> None:
        raise TypeError("Stage Zones against Rooms before composition")

    @property
    def zone_ids(self) -> frozenset[str]:
        return frozenset(self.by_id)


def stage_zones(
    zones: tuple[Zone, ...],
    roles: tuple[ZoneRoleBinding, ...],
    *,
    rooms: StagedRoomInventory,
) -> StagedZoneInventory:
    """Resolve one candidate; no live HA lookup or activation occurs here."""
    if type(zones) is not tuple or type(roles) is not tuple:
        raise TypeError("Zone candidate records must be immutable tuples")
    if type(rooms) is not StagedRoomInventory:
        raise TypeError("Zone staging requires staged Rooms")
    by_id: dict[str, Zone] = {}
    names: set[str] = set()
    for zone in zones:
        if type(zone) is not Zone:
            raise TypeError("Zone candidate requires concrete records")
        zone.__post_init__()
        if zone.zone_id in by_id:
            raise ValueError("Duplicate Zone id")
        name = presentation_name_key(zone.display_name, explicit=True)
        if name in names:
            raise ValueError("Duplicate Zone display name")
        if not zone.room_ids <= rooms.room_ids:
            raise ValueError("Zone refers to an unregistered Room")
        names.add(name)
        by_id[zone.zone_id] = zone
    roles_seen: set[ZoneRole] = set()
    thermal = frozenset(room.room_id for room in rooms.rooms if room.enclosure == "interior")
    for binding in roles:
        if type(binding) is not ZoneRoleBinding:
            raise TypeError("Zone role requires a concrete binding")
        binding.__post_init__()
        if binding.role in roles_seen:
            raise ValueError("Duplicate Zone role")
        roles_seen.add(binding.role)
        target_zone = by_id.get(binding.zone_id)
        if target_zone is None:
            raise ValueError("Zone role refers to an unregistered Zone")
        if binding.role == "thermal_envelope":
            if not target_zone.room_ids <= thermal:
                raise ValueError("Thermal envelope contains an exterior Room")
            thermal = target_zone.room_ids
    result = object.__new__(StagedZoneInventory)
    object.__setattr__(result, "rooms", rooms)
    object.__setattr__(result, "zones", zones)
    object.__setattr__(result, "roles", roles)
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "thermal_envelope_room_ids", thermal)
    return result
