"""Typed restart decode of Layer-2 Actuator declarations."""

from dataclasses import dataclass
from typing import cast

from ..contracts.location import Location, ScopeKind
from ..contracts.timing import Window
from ..runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    HoldScope,
    PowerRecoveryPolicy,
)
from ..runtime.registry_candidate import RegistryDefinitions
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedActuatorDefinitions:
    actuators: tuple[ActuatorDefinition, ...]


def _record(value: object, kind: type[object], names: frozenset[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Actuator archive item needs a tagged record")
    wrapper = cast(dict[str, object], value)
    if wrapper["$type"] != f"{kind.__module__}.{kind.__qualname__}":
        raise ValueError("Actuator archive item has an unknown type")
    raw = wrapper["$fields"]
    if type(raw) is not dict or raw.keys() != names:
        raise ValueError("Actuator archive item has an unknown field set")
    return cast(dict[str, object], raw)


def _location(value: object) -> Location:
    row = _record(value, Location, frozenset({"scope", "room_id", "zone_id", "room_ids"}))
    raw_ids = row["room_ids"]
    room_ids: frozenset[str] | None = None
    if raw_ids is not None:
        if type(raw_ids) is not dict or raw_ids.keys() != {"$set"}:
            raise ValueError("Actuator Location needs a tagged room set")
        values = cast(dict[str, object], raw_ids)["$set"]
        if type(values) is not list or any(type(item) is not str for item in values):
            raise ValueError("Actuator Location needs string room ids")
        items = cast(list[str], values)
        if items != sorted(set(items)):
            raise ValueError("Actuator Location needs canonical unique room ids")
        room_ids = frozenset(items)
    return Location(
        cast(ScopeKind, row["scope"]),
        cast(str | None, row["room_id"]),
        cast(str | None, row["zone_id"]),
        room_ids,
    )


def _window(value: object) -> Window | None:
    if value is None:
        return None
    row = _record(value, Window, frozenset({"seconds"}))
    return Window(cast(float, row["seconds"]))


def _channel(value: object) -> ActuatorChannel:
    row = _record(
        value,
        ActuatorChannel,
        frozenset(
            {
                "controlled_channel",
                "channel_kind",
                "observable_state_contract_id",
                "actuation_adapter_id",
                "hold_scope",
            }
        ),
    )
    return ActuatorChannel(
        cast(str, row["controlled_channel"]),
        cast(str, row["channel_kind"]),
        cast(str, row["observable_state_contract_id"]),
        cast(str, row["actuation_adapter_id"]),
        cast(HoldScope, row["hold_scope"]),
    )


def _actuator(value: object) -> ActuatorDefinition:
    row = _record(
        value,
        ActuatorDefinition,
        frozenset(
            {
                "actuator_id",
                "entity_id",
                "where",
                "opening_id",
                "is_external",
                "display_name",
                "actuator_role",
                "channels",
                "device_id",
                "hold_duration",
                "power_recovery_policy",
            }
        ),
    )
    raw_channels = row["channels"]
    if type(raw_channels) is not list:
        raise ValueError("Actuator archive channels need an array")
    return ActuatorDefinition(
        actuator_id=cast(str, row["actuator_id"]),
        entity_id=cast(str, row["entity_id"]),
        where=_location(row["where"]),
        opening_id=cast(str | None, row["opening_id"]),
        is_external=cast(bool | None, row["is_external"]),
        display_name=cast(str | None, row["display_name"]),
        actuator_role=cast(str | None, row["actuator_role"]),
        channels=tuple(_channel(item) for item in raw_channels),
        device_id=cast(str | None, row["device_id"]),
        hold_duration=_window(row["hold_duration"]),
        power_recovery_policy=cast(PowerRecoveryPolicy, row["power_recovery_policy"]),
    )


def decode_layer2_actuator_definitions(
    archive: Layer2DefinitionArchive,
) -> DecodedActuatorDefinitions:
    """Rebuild typed Actuators; core/HA staging revalidates their bindings."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Actuator restart decode needs a Layer-2 archive")
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or root.keys() != {"$type", "$fields"}:
        raise ValueError("Actuator archive has an unknown definition wrapper")
    if root["$type"] != f"{RegistryDefinitions.__module__}.{RegistryDefinitions.__qualname__}":
        raise ValueError("Actuator archive has an unknown definition type")
    inventories = root["$fields"]
    if type(inventories) is not dict or type(inventories.get("actuators")) is not list:
        raise ValueError("Actuator archive has an invalid inventory")
    return DecodedActuatorDefinitions(tuple(_actuator(item) for item in inventories["actuators"]))
