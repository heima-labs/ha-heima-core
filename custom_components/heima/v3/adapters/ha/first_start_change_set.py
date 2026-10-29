"""Decode first-start Layer-2 edits and stage one real registry candidate."""

from collections.abc import Mapping
from hashlib import sha256
from typing import Literal, cast

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.location import Location
from ...runtime.actuator_staging import ActuatorChannel, ActuatorDefinition, CoreChannelBinding
from ...runtime.core_formula_bootstrap import stage_core_registry_candidate
from ...runtime.declared_context_staging import GuestStayDefaults
from ...runtime.mapping_interpretation import stage_mapping_interpretation
from ...runtime.numeric_interpretation import build_core_unit_conversion_registry
from ...runtime.read_binding_inventory import StagedSensorRead, StateReadBinding
from ...runtime.registry_candidate import RegistryCandidate, RegistryDefinitions, RegistryHASnapshot
from ...runtime.room_staging import Room
from ...runtime.sensor_input_staging import stage_sensor_input
from ...runtime.sensor_staging import SensorDefinition
from ...runtime.topology_staging import Opening
from .binding_reader import HAStateRegistry
from .sensor_unit_snapshot import snapshot_quantitative_state_units

_EDIT_FIELDS = frozenset(
    {"owner_layer", "object_kind", "object_id", "operation", "expected_fingerprint", "payload"}
)
_ROOM_FIELDS = frozenset({"room_id", "ha_area_id", "display_name", "floor", "enclosure"})
_OPENING_FIELDS = frozenset(
    {"opening_id", "room_id", "type", "orientation", "other_side", "display_name"}
)
_SENSOR_FIELDS = frozenset(
    {
        "sensor_id",
        "entity_id",
        "where",
        "fact_type",
        "mapping",
        "default",
        "physical_evidence_admission",
        "correlation_group",
        "recovery_observation",
    }
)
_ACTUATOR_FIELDS = frozenset({"actuator_id", "entity_id", "where", "channels"})
_CHANNEL_FIELDS = frozenset(
    {
        "controlled_channel",
        "channel_kind",
        "observable_state_contract_id",
        "actuation_adapter_id",
        "hold_scope",
    }
)
FIRST_START_CORE_CHANNEL_BINDINGS = (
    CoreChannelBinding("binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True),
)


def _record(value: object, fields: frozenset[str], label: str) -> dict[str, object]:
    if type(value) is not dict or value.keys() != fields:
        raise ValueError(f"{label} needs its complete field set")
    return cast(dict[str, object], value)


def _string(value: object, label: str) -> str:
    if type(value) is not str:
        raise ValueError(f"{label} needs a string")
    return value


def _optional_string(value: object, label: str) -> str | None:
    if value is None:
        return None
    return _string(value, label)


def _location(value: object) -> Location:
    row = _record(value, frozenset({"scope", "room_id"}), "Location")
    scope = _string(row["scope"], "Location scope")
    room_id = _optional_string(row["room_id"], "Location room id")
    if scope == "casa" and room_id is None:
        return Location("casa")
    if scope == "room" and room_id is not None:
        return Location("room", room_id=room_id)
    raise ValueError("First-start Location needs casa or one Room")


def room_from_edit(raw: object) -> Room:
    edit = _record(raw, _EDIT_FIELDS, "Edit")
    if (edit["owner_layer"], edit["object_kind"], edit["operation"]) != ("layer2", "room", "add"):
        raise ValueError("This validator currently accepts a Layer-2 Room add")
    if edit["expected_fingerprint"] is not None:
        raise ValueError("A Room add has no expected fingerprint")
    row = _record(edit["payload"], _ROOM_FIELDS, "Room add")
    room_id = _string(row["room_id"], "Room id")
    if room_id != edit["object_id"]:
        raise ValueError("Room edit id differs from its definition")
    floor = row["floor"]
    enclosure = row["enclosure"]
    if type(floor) is not int or enclosure not in ("interior", "exterior"):
        raise ValueError("Room definition has an invalid field type")
    return Room(
        room_id,
        _optional_string(row["ha_area_id"], "Room HA area id"),
        _optional_string(row["display_name"], "Room display name"),
        floor,
        enclosure,
    )


def _opening(value: object) -> Opening:
    row = _record(value, _OPENING_FIELDS, "Opening")
    return Opening(
        _string(row["opening_id"], "Opening id"),
        _string(row["room_id"], "Opening Room id"),
        cast(
            Literal["door", "window", "door_window", "passage"],
            _string(row["type"], "Opening type"),
        ),
        cast(
            Literal[
                "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"
            ]
            | None,
            _optional_string(row["orientation"], "Opening orientation"),
        ),
        _string(row["other_side"], "Opening other side"),
        _optional_string(row["display_name"], "Opening display name"),
    )


def _sensor(value: object) -> SensorDefinition:
    row = _record(value, _SENSOR_FIELDS, "Sensor")
    mapping = row["mapping"]
    if type(mapping) is not dict or any(
        type(key) is not str or type(item) not in (bool, str) for key, item in mapping.items()
    ):
        raise ValueError("Sensor mapping needs string keys and boolean or string values")
    default = row["default"]
    if type(default) not in (bool, str):
        raise ValueError("Sensor mapping needs a boolean or string default")
    sensor_id = _string(row["sensor_id"], "Sensor id")
    entity_id = _string(row["entity_id"], "Sensor entity id")
    sensor_input = stage_sensor_input(
        StagedSensorRead(sensor_id, StateReadBinding(entity_id)),
        stage_mapping_interpretation(
            cast(dict[str, bool | str], mapping), default=cast(bool | str, default)
        ),
    )
    admission = row["physical_evidence_admission"]
    recovery = row["recovery_observation"]
    if admission not in (None, "immediate", "corroborating") or recovery not in (
        "none",
        "observed",
        "power_evidence",
    ):
        raise ValueError("Sensor evidence or recovery policy is invalid")
    return SensorDefinition(
        sensor_input,
        _location(row["where"]),
        _string(row["fact_type"], "Sensor fact type"),
        physical_evidence_admission=admission,
        correlation_group=_optional_string(row["correlation_group"], "Sensor correlation group"),
        recovery_observation=recovery,
    )


def _actuator(value: object) -> ActuatorDefinition:
    row = _record(value, _ACTUATOR_FIELDS, "Actuator")
    raw_channels = row["channels"]
    if type(raw_channels) is not list:
        raise ValueError("Actuator channels need an array")
    channels = tuple(
        ActuatorChannel(
            _string(channel["controlled_channel"], "Controlled channel"),
            _string(channel["channel_kind"], "Channel kind"),
            _string(channel["observable_state_contract_id"], "Observable contract"),
            _string(channel["actuation_adapter_id"], "Actuation adapter"),
            cast(
                Literal["channel", "changed_facets"], _string(channel["hold_scope"], "Hold scope")
            ),
        )
        for raw_channel in raw_channels
        for channel in (_record(raw_channel, _CHANNEL_FIELDS, "Actuator channel"),)
    )
    return ActuatorDefinition(
        _string(row["actuator_id"], "Actuator id"),
        _string(row["entity_id"], "Actuator entity id"),
        _location(row["where"]),
        channels=channels,
    )


def stage_first_start_change_set(
    change_set: object,
    *,
    area_names: Mapping[str, str],
    states: HAStateRegistry,
) -> RegistryCandidate:
    """Stage first-install additions as one candidate, including cross-edit references."""
    envelope = _record(
        change_set, frozenset({"base_composed_generation_id", "edits"}), "Change set"
    )
    if envelope["base_composed_generation_id"] is not None:
        raise ValueError("First-install change set base must be null")
    raw_edits = envelope["edits"]
    if type(raw_edits) is not list:
        raise ValueError("Change set edits need an array")
    rooms: list[Room] = []
    openings: list[Opening] = []
    sensors: list[SensorDefinition] = []
    actuators: list[ActuatorDefinition] = []
    keys: list[tuple[str, str, str]] = []
    for raw_edit in raw_edits:
        edit = _record(raw_edit, _EDIT_FIELDS, "Edit")
        if edit["owner_layer"] != "layer2" or edit["operation"] != "add":
            raise ValueError("First-install change set accepts Layer-2 additions")
        if edit["expected_fingerprint"] is not None:
            raise ValueError("An add has no expected fingerprint")
        kind = _string(edit["object_kind"], "Object kind")
        object_id = _string(edit["object_id"], "Object id")
        keys.append(("layer2", kind, object_id))
        if kind == "room":
            rooms.append(room_from_edit(raw_edit))
        elif kind == "opening":
            opening = _opening(edit["payload"])
            if opening.opening_id != object_id:
                raise ValueError("Opening edit id differs from its definition")
            openings.append(opening)
        elif kind == "sensor":
            sensor = _sensor(edit["payload"])
            if sensor.sensor_id != object_id:
                raise ValueError("Sensor edit id differs from its definition")
            sensors.append(sensor)
        elif kind == "actuator":
            actuator = _actuator(edit["payload"])
            if actuator.actuator_id != object_id:
                raise ValueError("Actuator edit id differs from its definition")
            actuators.append(actuator)
        else:
            raise ValueError("First-install edit kind is not yet supported")
    if keys != sorted(set(keys)):
        raise ValueError("Change set edits need canonical unique order")
    digest = sha256(canonical_json_bytes(envelope)).hexdigest()
    definitions = RegistryDefinitions(
        tuple(rooms),
        (),
        (),
        tuple(openings),
        (),
        tuple(sensors),
        (),
        tuple(actuators),
        (),
        GuestStayDefaults(()),
    )
    state_get = states.get
    entity_names: dict[str, str] = {}
    for actuator in actuators:
        state = state_get(actuator.entity_id)
        if state is None:
            continue
        name = state.attributes.get("friendly_name")
        entity_names[actuator.entity_id] = name if type(name) is str else actuator.entity_id
    snapshot = RegistryHASnapshot(
        area_names,
        (),
        frozenset(),
        frozenset(),
        entity_names,
        snapshot_quantitative_state_units(states, tuple(sensors)),
    )
    return stage_core_registry_candidate(
        f"layer2-{digest}",
        definitions,
        snapshot,
        core_channel_bindings=FIRST_START_CORE_CHANNEL_BINDINGS,
        core_unit_registry=build_core_unit_conversion_registry(frozenset(), ()),
    )
