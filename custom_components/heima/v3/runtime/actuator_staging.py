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
from .staging_error import StagingErrorCode, StagingFailure
from .topology_staging import StagedTopology
from .zone_staging import StagedZoneInventory

type PowerRecoveryPolicy = Literal["reconcile", "never", "require_confirmation"]
type HoldScope = Literal["channel", "changed_facets"]


@dataclass(frozen=True, slots=True)
class ActuatorDefaults:
    hold_duration: Window = Window(1800)

    def __post_init__(self) -> None:
        try:
            Window.__post_init__(self.hold_duration)
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/hold_duration", "Hold duration must be positive"
            ) from error


def _identifier(value: str, label: str, path: str | None = None) -> None:
    if not value:
        raise StagingFailure("required", path, f"{label} must be nonempty")
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, f"{label} is invalid") from error


@dataclass(frozen=True, slots=True)
class ActuatorChannel:
    controlled_channel: str
    channel_kind: str
    observable_state_contract_id: str
    actuation_adapter_id: str
    hold_scope: HoldScope = "channel"

    def __post_init__(self) -> None:
        for value, label, path in (
            (self.controlled_channel, "Controlled channel", "/controlled_channel"),
            (self.channel_kind, "Channel kind", "/channel_kind"),
            (
                self.observable_state_contract_id,
                "Observable state contract",
                "/observable_state_contract_id",
            ),
            (self.actuation_adapter_id, "Actuation adapter", "/actuation_adapter_id"),
        ):
            _identifier(value, label, path)
        if self.hold_scope not in ("channel", "changed_facets"):
            raise StagingFailure("invalid_value", "/hold_scope", "Unknown channel hold scope")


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
        _identifier(self.actuator_id, "Actuator id", "/actuator_id")
        if fullmatch("[a-z_]+\\.[a-z0-9_]+", self.entity_id) is None:
            raise StagingFailure(
                "invalid_value", "/entity_id", "Actuator requires a canonical HA entity id"
            )
        try:
            Location.__post_init__(self.where)
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/where", "Actuator Location is invalid"
            ) from error
        for value, label, path in (
            (self.opening_id, "Actuator Opening id", "/opening_id"),
            (self.device_id, "Actuator device id", "/device_id"),
            (self.actuator_role, "Actuator role", "/actuator_role"),
        ):
            if value is not None:
                _identifier(value, label, path)
        if self.is_external is not None and type(self.is_external) is not bool:
            raise StagingFailure(
                "invalid_type",
                "/is_external",
                "Actuator exterior property must be boolean or absent",
            )
        if self.display_name is not None:
            presentation_name_key(self.display_name, explicit=True)
        for index, channel in enumerate(self.channels):
            try:
                channel.__post_init__()
            except StagingFailure as failure:
                raise failure.prefix(f"/channels/{index}") from failure
        if self.hold_duration is not None:
            try:
                Window.__post_init__(self.hold_duration)
            except (TypeError, ValueError) as error:
                raise StagingFailure(
                    "invalid_value", "/hold_duration", "Actuator hold duration is invalid"
                ) from error
        if self.power_recovery_policy not in ("reconcile", "never", "require_confirmation"):
            raise StagingFailure(
                "invalid_value", "/power_recovery_policy", "Unknown Actuator power recovery policy"
            )


@dataclass(frozen=True, slots=True)
class CoreChannelBinding:
    """One core-approved semantic binding, supplied by the installed core."""

    channel_kind: str
    observable_state_contract_id: str
    actuation_adapter_id: str
    ha_domains: frozenset[str]
    complete_changed_facets: bool
    suggestion_match: Literal["auto", "review_required"] | None = None
    suggestion_question: str | None = None

    def __post_init__(self) -> None:
        for value in (
            self.channel_kind,
            self.observable_state_contract_id,
            self.actuation_adapter_id,
        ):
            _identifier(value, "Core channel binding id")
        if not self.ha_domains:
            raise StagingFailure("required", None, "Core channel binding requires HA domains")
        for domain in self.ha_domains:
            if fullmatch("[a-z_]+", domain) is None:
                raise StagingFailure(
                    "invalid_value", None, "Core channel binding has an invalid HA domain"
                )

    @property
    def key(self) -> tuple[str, str, str]:
        return (
            self.channel_kind,
            self.observable_state_contract_id,
            self.actuation_adapter_id,
        )


INITIAL_CORE_CHANNEL_BINDINGS = (
    CoreChannelBinding(
        "light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True, "auto"
    ),
    CoreChannelBinding(
        "light",
        "light_state_v1",
        "ha_switch_v1",
        frozenset({"switch"}),
        True,
        "review_required",
        "question.layer2.channel.ha_switch_v1",
    ),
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
        raise StagingFailure(
            "unknown_reference",
            "/where/room_id",
            "Actuator Room is not registered",
            {"reference_kind": "room"},
        )
    if where.scope == "zone" and where.zone_id not in zones:
        raise StagingFailure(
            "unknown_reference",
            "/where/zone_id",
            "Actuator Zone is not registered",
            {"reference_kind": "zone"},
        )
    if where.scope == "rooms":
        assert where.room_ids is not None
        if not where.room_ids.issubset(rooms):
            raise StagingFailure(
                "unknown_reference",
                "/where/room_ids",
                "Actuator Rooms are not all registered",
                {"reference_kind": "room"},
            )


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
    if zones.rooms is not rooms or topology.rooms is not rooms:
        raise StagingFailure(
            "conflict", None, "Actuator staging requires one shared spatial candidate"
        )
    if not isinstance(ha_entity_names, Mapping):
        raise StagingFailure(
            "invalid_type", None, "Actuator staging requires an HA entity-name snapshot"
        )
    bindings: dict[tuple[str, str, str], CoreChannelBinding] = {}
    adapter_ids: set[str] = set()
    for binding in core_bindings:
        binding.__post_init__()
        if binding.actuation_adapter_id in adapter_ids:
            raise StagingFailure("duplicate", None, "Duplicate core channel binding")
        adapter_ids.add(binding.actuation_adapter_id)
        bindings[binding.key] = binding
    by_id: dict[str, ActuatorDefinition] = {}
    entities: set[str] = set()
    names: set[tuple[Location, str]] = set()
    exposed: dict[str, bool] = {}
    fingerprints: dict[str, str] = {}
    recovery: list[ResolvedRecoveryChannel] = []
    for actuator in actuators:

        def actuator_failure(
            code: StagingErrorCode, path: str | None, message: str
        ) -> StagingFailure:
            return StagingFailure(code, path, message).bind(
                "layer2", "actuator", actuator.actuator_id
            )

        try:
            actuator.__post_init__()
        except StagingFailure as failure:
            raise failure.bind("layer2", "actuator", actuator.actuator_id) from failure
        if actuator.actuator_id in by_id:
            raise actuator_failure("duplicate", "/actuator_id", "Duplicate Actuator id")
        if actuator.entity_id in entities:
            raise actuator_failure(
                "duplicate", "/entity_id", "Duplicate Actuator HA entity ownership"
            )
        if actuator.entity_id not in ha_entity_names:
            raise actuator_failure(
                "unknown_reference",
                "/entity_id",
                "Actuator HA entity is absent from staging snapshot",
            )
        try:
            _resolve_location(actuator.where, rooms.room_ids, zones.zone_ids)
        except StagingFailure as failure:
            raise failure.bind("layer2", "actuator", actuator.actuator_id) from failure
        opening = None
        if actuator.opening_id is not None:
            opening = topology.by_opening_id.get(actuator.opening_id)
            if opening is None or opening.type == "passage":
                raise actuator_failure(
                    "unknown_reference",
                    "/opening_id",
                    "Actuator Opening is missing or is a passage",
                )
            if actuator.where != Location("room", room_id=opening.room_id):
                raise actuator_failure(
                    "conflict", "/opening_id", "Actuator Opening must belong to its Room"
                )
        room_id = actuator.where.room_id
        room_exterior = room_id is not None and topology.enclosure_by_room[room_id] == "exterior"
        opening_exterior = opening is not None and topology.opening_faces_exterior(
            opening.opening_id
        )
        if actuator.is_external is True and not (room_exterior or opening_exterior):
            raise actuator_failure(
                "invalid_value", "/is_external", "Exterior Actuator must face an exterior side"
            )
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
                raise actuator_failure(
                    "duplicate", "/display_name", "Duplicate explicit Actuator name within Location"
                )
            names.add(key)
        seen_channels: set[str] = set()
        channel_fingerprint: list[tuple[object, ...]] = []
        for index, channel in enumerate(actuator.channels):
            if channel.controlled_channel in seen_channels:
                raise actuator_failure(
                    "duplicate",
                    f"/channels/{index}/controlled_channel",
                    "Duplicate controlled channel within Actuator",
                )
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
                or actuator.entity_id.partition(".")[0] not in resolved_binding.ha_domains
            ):
                raise actuator_failure(
                    "unknown_reference",
                    f"/channels/{index}",
                    "Actuator channel has no compatible core binding",
                )
            if channel.hold_scope == "changed_facets":
                if resolved_binding.key in {
                    binding.key for binding in INITIAL_CORE_CHANNEL_BINDINGS
                }:
                    raise actuator_failure(
                        "invalid_value",
                        f"/channels/{index}/hold_scope",
                        "Initial core light channel requires channel hold scope",
                    )
                if not resolved_binding.complete_changed_facets:
                    raise actuator_failure(
                        "invalid_value",
                        f"/channels/{index}/hold_scope",
                        "Changed-facet hold needs a complete adapter proof",
                    )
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
