"""Immutable Layer-2 Actuator inventory with resolved channel identities."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from re import fullmatch
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..contracts.timing import Window
from .recovery_generation_handoff import ResolvedRecoveryChannel
from .room_staging import StagedRoomInventory, presentation_name_key
from .topology_staging import StagedTopology
from .zone_staging import StagedZoneInventory

type PowerRecoveryPolicy = Literal["reconcile", "never", "require_confirmation"]
type HoldScope = Literal["channel", "changed_facets"]


def _identifier(value: object, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class ActuatorChannel:
    controlled_channel: str
    channel_kind: str
    observable_state_contract_id: str
    actuation_adapter_id: str
    hold_scope: HoldScope = "channel"

    def __post_init__(self) -> None:
        for value, label in (
            (self.controlled_channel, "Controlled channel"),
            (self.channel_kind, "Channel kind"),
            (self.observable_state_contract_id, "Observable state contract"),
            (self.actuation_adapter_id, "Actuation adapter"),
        ):
            _identifier(value, label)
        if self.hold_scope not in ("channel", "changed_facets"):
            raise ValueError("Unknown channel hold scope")


@dataclass(frozen=True, slots=True)
class ActuatorDefinition:
    actuator_id: str
    entity_id: str
    where: Location
    opening_id: str | None = None
    is_external: bool | None = None
    display_name: str | None = None
    actuator_role: str | None = None
    channels: tuple[ActuatorChannel, ...] = ()
    device_id: str | None = None
    hold_duration: Window | None = None
    power_recovery_policy: PowerRecoveryPolicy = "never"

    def __post_init__(self) -> None:
        _identifier(self.actuator_id, "Actuator id")
        if (
            type(self.entity_id) is not str
            or fullmatch(r"[a-z_]+\.[a-z0-9_]+", self.entity_id) is None
        ):
            raise ValueError("Actuator requires a canonical HA entity id")
        if type(self.where) is not Location:
            raise TypeError("Actuator requires a concrete Location")
        Location.__post_init__(self.where)
        for value, label in (
            (self.opening_id, "Actuator Opening id"),
            (self.device_id, "Actuator device id"),
            (self.actuator_role, "Actuator role"),
        ):
            if value is not None:
                _identifier(value, label)
        if self.is_external is not None and type(self.is_external) is not bool:
            raise TypeError("Actuator exterior property must be boolean or absent")
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        if type(self.channels) is not tuple:
            raise TypeError("Actuator channels must be an immutable tuple")
        for channel in self.channels:
            if type(channel) is not ActuatorChannel:
                raise TypeError("Actuator requires concrete channel definitions")
            channel.__post_init__()
        if self.hold_duration is not None:
            if type(self.hold_duration) is not Window:
                raise TypeError("Actuator hold duration requires a Window")
            Window.__post_init__(self.hold_duration)
        if self.power_recovery_policy not in ("reconcile", "never", "require_confirmation"):
            raise ValueError("Unknown Actuator power recovery policy")


@dataclass(frozen=True, slots=True)
class CoreChannelBinding:
    """One core-approved semantic binding, supplied by the installed core."""

    channel_kind: str
    observable_state_contract_id: str
    actuation_adapter_id: str
    ha_domains: frozenset[str]
    complete_changed_facets: bool

    def __post_init__(self) -> None:
        for value in (
            self.channel_kind,
            self.observable_state_contract_id,
            self.actuation_adapter_id,
        ):
            _identifier(value, "Core channel binding id")
        if type(self.ha_domains) is not frozenset or not self.ha_domains:
            raise ValueError("Core channel binding requires HA domains")
        for domain in self.ha_domains:
            if type(domain) is not str or fullmatch(r"[a-z_]+", domain) is None:
                raise ValueError("Core channel binding has an invalid HA domain")
        if type(self.complete_changed_facets) is not bool:
            raise TypeError("Core changed-facet proof flag must be boolean")

    @property
    def key(self) -> tuple[str, str, str]:
        return (
            self.channel_kind,
            self.observable_state_contract_id,
            self.actuation_adapter_id,
        )


@dataclass(frozen=True, slots=True, init=False)
class StagedActuatorInventory:
    actuators: tuple[ActuatorDefinition, ...]
    by_id: Mapping[str, ActuatorDefinition]
    weather_exposed: Mapping[str, bool]
    semantic_fingerprints: Mapping[str, str]
    recovery_channels: tuple[ResolvedRecoveryChannel, ...]

    def __init__(self) -> None:
        raise TypeError("Stage Actuators against spatial and core channel bindings")


def _resolve_location(where: Location, rooms: frozenset[str], zones: frozenset[str]) -> None:
    if where.scope == "room" and where.room_id not in rooms:
        raise ValueError("Actuator Room is not registered")
    if where.scope == "zone" and where.zone_id not in zones:
        raise ValueError("Actuator Zone is not registered")
    if where.scope == "rooms":
        assert where.room_ids is not None
        if not where.room_ids.issubset(rooms):
            raise ValueError("Actuator Rooms are not all registered")


def stage_actuators(
    actuators: tuple[ActuatorDefinition, ...],
    *,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    topology: StagedTopology,
    ha_entity_names: Mapping[str, str],
    core_bindings: tuple[CoreChannelBinding, ...],
) -> StagedActuatorInventory:
    """Resolve candidate identities; no command or generation activation occurs."""
    if type(actuators) is not tuple or type(core_bindings) is not tuple:
        raise TypeError("Actuator staging requires immutable records and core bindings")
    if type(rooms) is not StagedRoomInventory or type(zones) is not StagedZoneInventory:
        raise TypeError("Actuator staging requires staged Rooms and Zones")
    if (
        type(topology) is not StagedTopology
        or zones.rooms is not rooms
        or topology.rooms is not rooms
    ):
        raise ValueError("Actuator staging requires one shared spatial candidate")
    if not isinstance(ha_entity_names, Mapping):
        raise TypeError("Actuator staging requires an HA entity-name snapshot")
    bindings: dict[tuple[str, str, str], CoreChannelBinding] = {}
    for binding in core_bindings:
        if type(binding) is not CoreChannelBinding:
            raise TypeError("Core channel registry requires concrete bindings")
        binding.__post_init__()
        if binding.key in bindings:
            raise ValueError("Duplicate core channel binding")
        bindings[binding.key] = binding
    by_id: dict[str, ActuatorDefinition] = {}
    entities: set[str] = set()
    names: set[tuple[Location, str]] = set()
    exposed: dict[str, bool] = {}
    fingerprints: dict[str, str] = {}
    recovery: list[ResolvedRecoveryChannel] = []
    for actuator in actuators:
        if type(actuator) is not ActuatorDefinition:
            raise TypeError("Actuator staging requires concrete definitions")
        actuator.__post_init__()
        if actuator.actuator_id in by_id or actuator.entity_id in entities:
            raise ValueError("Duplicate Actuator id or HA entity ownership")
        if actuator.entity_id not in ha_entity_names:
            raise ValueError("Actuator HA entity is absent from staging snapshot")
        _resolve_location(actuator.where, rooms.room_ids, zones.zone_ids)
        opening = None
        if actuator.opening_id is not None:
            opening = topology.by_opening_id.get(actuator.opening_id)
            if opening is None or opening.type == "passage":
                raise ValueError("Actuator Opening is missing or is a passage")
            if actuator.where != Location("room", room_id=opening.room_id):
                raise ValueError("Actuator Opening must belong to its Room")
        room_id = actuator.where.room_id
        room_exterior = room_id is not None and topology.enclosure_by_room[room_id] == "exterior"
        opening_exterior = opening is not None and topology.opening_faces_exterior(
            opening.opening_id
        )
        if actuator.is_external is True and not (room_exterior or opening_exterior):
            raise ValueError("Exterior Actuator must face an exterior side")
        exposed[actuator.actuator_id] = bool(
            actuator.is_external is True
            or room_exterior
            or (actuator.is_external is None and opening_exterior)
        )
        if actuator.display_name is not None:
            key = (
                actuator.where,
                presentation_name_key(actuator.display_name, explicit=True),
            )
            if key in names:
                raise ValueError("Duplicate explicit Actuator name within Location")
            names.add(key)
        seen_channels: set[str] = set()
        channel_fingerprint: list[tuple[object, ...]] = []
        for channel in actuator.channels:
            if channel.controlled_channel in seen_channels:
                raise ValueError("Duplicate controlled channel within Actuator")
            seen_channels.add(channel.controlled_channel)
            resolved_binding = bindings.get(
                (
                    channel.channel_kind,
                    channel.observable_state_contract_id,
                    channel.actuation_adapter_id,
                )
            )
            if (
                resolved_binding is None
                or actuator.entity_id.split(".", 1)[0] not in resolved_binding.ha_domains
            ):
                raise ValueError("Actuator channel has no compatible core binding")
            if (
                channel.hold_scope == "changed_facets"
                and not resolved_binding.complete_changed_facets
            ):
                raise ValueError("Changed-facet hold needs a complete adapter proof")
            channel_fingerprint.append(
                (
                    *resolved_binding.key,
                    tuple(sorted(resolved_binding.ha_domains)),
                    resolved_binding.complete_changed_facets,
                    channel.controlled_channel,
                    channel.hold_scope,
                )
            )
        semantic = sha256(
            canonical_json_bytes(
                {
                    "actuator_id": actuator.actuator_id,
                    "entity_id": actuator.entity_id,
                    "where": actuator.where.key,
                    "opening_id": actuator.opening_id,
                    "weather_exposed": exposed[actuator.actuator_id],
                    "hold_duration": (
                        actuator.hold_duration.seconds
                        if actuator.hold_duration is not None
                        else None
                    ),
                    "policy": actuator.power_recovery_policy,
                    "channels": sorted(channel_fingerprint),
                }
            )
        ).hexdigest()
        fingerprints[actuator.actuator_id] = semantic
        for channel in actuator.channels:
            recovery.append(
                ResolvedRecoveryChannel(
                    actuator.actuator_id,
                    channel.controlled_channel,
                    actuator.power_recovery_policy,
                    semantic,
                )
            )
        by_id[actuator.actuator_id] = actuator
        entities.add(actuator.entity_id)
    result = object.__new__(StagedActuatorInventory)
    object.__setattr__(result, "actuators", actuators)
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "weather_exposed", MappingProxyType(exposed))
    object.__setattr__(result, "semantic_fingerprints", MappingProxyType(fingerprints))
    object.__setattr__(
        result,
        "recovery_channels",
        tuple(sorted(recovery, key=lambda c: (c.actuator_id, c.controlled_channel))),
    )
    return result
