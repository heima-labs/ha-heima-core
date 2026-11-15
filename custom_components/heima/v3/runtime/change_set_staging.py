"""Decode a configuration change set and stage its Layer-2 candidate."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..contracts.timing import Window, validate_duration
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS, ActuatorChannel, ActuatorDefinition
from .core_formula_bootstrap import build_initial_core_unit_registry, stage_core_registry_candidate
from .declared_context_staging import GuestStayDefaults
from .fusion_staging import FactRef, FormulaStrategy, FusionRule, Stability
from .mapping_interpretation import stage_mapping_interpretation
from .numeric_interpretation import NumericInterpretation, stage_quantitative_unit_contract
from .object_diff import object_diff
from .person_staging import Person
from .read_binding_inventory import StagedSensorRead, StateReadBinding
from .registry_candidate import (
    RegistryCandidate,
    RegistryDefinitions,
    RegistryHASnapshot,
)
from .room_staging import Room
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition
from .staging_error import StagingFailure
from .topology_staging import Opening

_EDIT_FIELDS = frozenset(
    {
        "owner_layer",
        "object_kind",
        "object_id",
        "operation",
        "expected_fingerprint",
        "payload",
    }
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
_NUMERIC_SENSOR_FIELDS = frozenset({"sensor_id", "entity_id", "where", "fact_type", "unit"})
_ACTUATOR_FIELDS = frozenset({"actuator_id", "entity_id", "where", "channels"})
_PERSON_FIELDS = frozenset({"ha_person_id", "household_role", "ha_user_id"})
_CHANNEL_FIELDS = frozenset(
    {
        "controlled_channel",
        "channel_kind",
        "observable_state_contract_id",
        "actuation_adapter_id",
        "hold_scope",
    }
)
_FUSION_FIELDS = frozenset({"fusion_id", "inputs", "configuration", "where", "stability"})
_FUSION_INPUT_FIELDS = frozenset({"fact_type", "where"})
_FUSION_STABILITY_FIELDS = frozenset({"to_true", "to_false", "unavailable_grace"})
_HYSTERESIS_FIELDS = frozenset({"fusion_id", "formula_id", "input", "configuration", "produces"})
_HYSTERESIS = "numeric.hysteresis_condition.v1"


@dataclass(frozen=True, slots=True)
class DecodedChangeSet:
    generation_id: str
    definitions: RegistryDefinitions
    changes: tuple[dict[str, object], ...]
    layer5_edits: tuple[dict[str, object], ...] = ()


def fingerprint_change_set(change_set: object) -> str:
    """Identify the exact request for idempotent operation matching."""
    return sha256(canonical_json_bytes(change_set)).hexdigest()


def _record(value: object, fields: frozenset[str], label: str) -> dict[str, object]:
    if type(value) is not dict:
        raise StagingFailure("invalid_type", None, f"{label} needs its complete field set")
    missing = fields - value.keys()
    if missing:
        path = f"/{next(iter(missing))}" if len(missing) == 1 else None
        raise StagingFailure("required", path, f"{label} needs its complete field set")
    if value.keys() != fields:
        raise StagingFailure("invalid_value", None, f"{label} needs its complete field set")
    return cast(dict[str, object], value)


def _string(value: object, label: str, path: str | None = None) -> str:
    if type(value) is not str:
        raise StagingFailure("invalid_type", path, f"{label} needs a string")
    return value


def _optional_string(value: object, label: str, path: str | None = None) -> str | None:
    if value is None:
        return None
    return _string(value, label, path)


def _location(value: object, path: str = "") -> Location:
    try:
        row = _record(value, frozenset({"scope", "room_id"}), "Location")
        scope = _string(row["scope"], "Location scope", "/scope")
        room_id = _optional_string(row["room_id"], "Location room id", "/room_id")
    except StagingFailure as failure:
        raise failure.prefix(path) from failure
    try:
        if scope == "casa" and room_id is None:
            return Location("casa")
        if scope == "room" and room_id is not None:
            return Location("room", room_id=room_id)
    except (TypeError, ValueError) as error:
        raise StagingFailure(
            "invalid_value", path or None, "First-start Location is invalid"
        ) from error
    raise StagingFailure(
        "invalid_value", path or None, "First-start Location needs casa or one Room"
    )


def room_from_edit(raw: object) -> Room:
    edit = _record(raw, _EDIT_FIELDS, "Edit")
    if (edit["owner_layer"], edit["object_kind"], edit["operation"]) != (
        "layer2",
        "room",
        "add",
    ):
        raise StagingFailure(
            "unsupported", None, "This validator currently accepts a Layer-2 Room add"
        )
    if edit["expected_fingerprint"] is not None:
        raise StagingFailure("invalid_value", None, "A Room add has no expected fingerprint")
    row = _record(edit["payload"], _ROOM_FIELDS, "Room add")
    room_id = _string(row["room_id"], "Room id", "/room_id")
    if room_id != edit["object_id"]:
        raise StagingFailure("conflict", "/room_id", "Room edit id differs from its definition")
    floor = row["floor"]
    enclosure = row["enclosure"]
    if type(floor) is not int:
        raise StagingFailure("invalid_type", "/floor", "Room definition has an invalid field type")
    if enclosure not in ("interior", "exterior"):
        raise StagingFailure(
            "invalid_value", "/enclosure", "Room definition has an invalid field type"
        )
    return Room(
        room_id,
        _optional_string(row["ha_area_id"], "Room HA area id", "/ha_area_id"),
        _optional_string(row["display_name"], "Room display name", "/display_name"),
        floor,
        enclosure,
    )


def _opening(value: object) -> Opening:
    row = _record(value, _OPENING_FIELDS, "Opening")
    return Opening(
        _string(row["opening_id"], "Opening id", "/opening_id"),
        _string(row["room_id"], "Opening Room id", "/room_id"),
        cast(
            Literal["door", "window", "door_window", "passage"],
            _string(row["type"], "Opening type", "/type"),
        ),
        cast(
            Literal[
                "north",
                "northeast",
                "east",
                "southeast",
                "south",
                "southwest",
                "west",
                "northwest",
            ]
            | None,
            _optional_string(row["orientation"], "Opening orientation", "/orientation"),
        ),
        _string(row["other_side"], "Opening other side", "/other_side"),
        _optional_string(row["display_name"], "Opening display name", "/display_name"),
    )


def _numeric_sensor(row: dict[str, object]) -> SensorDefinition:
    """Decode one HA-state quantitative Sensor with an identity unit contract."""
    sensor_id = _string(row["sensor_id"], "Sensor id", "/sensor_id")
    entity_id = _string(row["entity_id"], "Sensor entity id", "/entity_id")
    unit = _string(row["unit"], "Sensor unit", "/unit")
    try:
        contract = stage_quantitative_unit_contract(
            source_unit=unit,
            canonical_unit=unit,
            source_unit_authority="ha_state_metadata",
            conversion_ref=None,
            registry=build_initial_core_unit_registry(),
        )
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", "/unit", "Sensor unit is not a core unit") from error
    try:
        sensor_input = stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(entity_id)),
            NumericInterpretation(),
            unit_contract=contract,
            expected_unit=unit,
            staged_source_unit=unit,
        )
    except (TypeError, ValueError) as error:
        raise StagingFailure(
            "invalid_value", "/entity_id", "Sensor read binding is invalid"
        ) from error
    return SensorDefinition(
        sensor_input,
        _location(row["where"], "/where"),
        _string(row["fact_type"], "Sensor fact type", "/fact_type"),
    )


def _sensor(value: object) -> SensorDefinition:
    if type(value) is dict and value.keys() == _NUMERIC_SENSOR_FIELDS:
        return _numeric_sensor(cast(dict[str, object], value))
    row = _record(value, _SENSOR_FIELDS, "Sensor")
    mapping = row["mapping"]
    if type(mapping) is not dict or any(
        type(key) is not str or type(item) not in (bool, str) for key, item in mapping.items()
    ):
        raise StagingFailure(
            "invalid_type",
            "/mapping",
            "Sensor mapping needs string keys and boolean or string values",
        )
    default = row["default"]
    if type(default) not in (bool, str):
        raise StagingFailure(
            "invalid_type", "/default", "Sensor mapping needs a boolean or string default"
        )
    sensor_id = _string(row["sensor_id"], "Sensor id", "/sensor_id")
    entity_id = _string(row["entity_id"], "Sensor entity id", "/entity_id")
    try:
        interpretation = stage_mapping_interpretation(
            cast(dict[str, bool | str], mapping), default=cast(bool | str, default)
        )
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", "/mapping", "Sensor mapping is invalid") from error
    try:
        sensor_input = stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(entity_id)), interpretation
        )
    except (TypeError, ValueError) as error:
        raise StagingFailure(
            "invalid_value", "/entity_id", "Sensor read binding is invalid"
        ) from error
    admission = row["physical_evidence_admission"]
    recovery = row["recovery_observation"]
    if admission not in (None, "immediate", "corroborating") or recovery not in (
        "none",
        "observed",
        "power_evidence",
    ):
        path = (
            "/physical_evidence_admission"
            if admission not in (None, "immediate", "corroborating")
            else "/recovery_observation"
        )
        raise StagingFailure("invalid_value", path, "Sensor evidence or recovery policy is invalid")
    return SensorDefinition(
        sensor_input,
        _location(row["where"], "/where"),
        _string(row["fact_type"], "Sensor fact type", "/fact_type"),
        physical_evidence_admission=admission,
        correlation_group=_optional_string(
            row["correlation_group"], "Sensor correlation group", "/correlation_group"
        ),
        recovery_observation=recovery,
    )


def _actuator(value: object) -> ActuatorDefinition:
    if type(value) is not dict or value.keys() not in (
        _ACTUATOR_FIELDS,
        _ACTUATOR_FIELDS | {"hold_duration"},
    ):
        raise StagingFailure("required", None, "Actuator needs its complete field set")
    row = cast(dict[str, object], value)
    raw_channels = row["channels"]
    if type(raw_channels) is not list:
        raise StagingFailure("invalid_type", "/channels", "Actuator channels need an array")
    channels: list[ActuatorChannel] = []
    for index, raw_channel in enumerate(raw_channels):
        prefix = f"/channels/{index}"
        try:
            channel = _record(raw_channel, _CHANNEL_FIELDS, "Actuator channel")
            channels.append(
                ActuatorChannel(
                    _string(
                        channel["controlled_channel"], "Controlled channel", "/controlled_channel"
                    ),
                    _string(channel["channel_kind"], "Channel kind", "/channel_kind"),
                    _string(
                        channel["observable_state_contract_id"],
                        "Observable contract",
                        "/observable_state_contract_id",
                    ),
                    _string(
                        channel["actuation_adapter_id"],
                        "Actuation adapter",
                        "/actuation_adapter_id",
                    ),
                    cast(
                        Literal["channel", "changed_facets"],
                        _string(channel["hold_scope"], "Hold scope", "/hold_scope"),
                    ),
                )
            )
        except StagingFailure as failure:
            raise failure.prefix(prefix) from failure
    hold_duration = None
    if row.get("hold_duration") is not None:
        try:
            hold_duration = Window(validate_duration(row["hold_duration"]))
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/hold_duration", "Actuator hold duration is invalid"
            ) from error
    return ActuatorDefinition(
        _string(row["actuator_id"], "Actuator id", "/actuator_id"),
        _string(row["entity_id"], "Actuator entity id", "/entity_id"),
        _location(row["where"], "/where"),
        channels=tuple(channels),
        hold_duration=hold_duration,
    )


def _person(value: object) -> Person:
    row = _record(value, _PERSON_FIELDS, "Person")
    role = _string(row["household_role"], "Person household role")
    if role not in ("resident", "guest"):
        raise StagingFailure(
            "invalid_value", "/household_role", "Person household role must be resident or guest"
        )
    return Person(
        _string(row["ha_person_id"], "HA person id", "/ha_person_id"),
        cast(Literal["resident", "guest"], role),
        _optional_string(row["ha_user_id"], "Person HA user id", "/ha_user_id"),
    )


def _hysteresis_fusion(row: dict[str, object]) -> FusionRule:
    """Decode one numeric hysteresis condition; its output sits at the input Location."""
    try:
        source = _record(row["input"], _FUSION_INPUT_FIELDS, "Hysteresis input")
        source_ref = FactRef(
            _string(source["fact_type"], "Hysteresis input fact type", "/fact_type"),
            _location(source["where"], "/where"),
        )
    except StagingFailure as failure:
        raise failure.prefix("/input") from failure
    produces = _string(row["produces"], "Hysteresis output fact type", "/produces")
    return FusionRule(
        _string(row["fusion_id"], "Fusion id", "/fusion_id"),
        (source_ref, FactRef(produces, source_ref.where, previous_cycle=True)),
        FormulaStrategy(_HYSTERESIS, cast(dict[str, object], row["configuration"])),
        produces,
        source_ref.where,
    )


def _physical_fusion(value: object) -> FusionRule:
    """Decode the physical-evidence Fusion shape or one numeric hysteresis condition."""
    if type(value) is dict and value.get("formula_id") == _HYSTERESIS:
        return _hysteresis_fusion(_record(value, _HYSTERESIS_FIELDS, "Hysteresis Fusion"))
    row = _record(value, _FUSION_FIELDS, "Physical Fusion")
    raw_inputs = row["inputs"]
    if type(raw_inputs) is not list or not raw_inputs:
        raise StagingFailure("required", "/inputs", "Physical Fusion needs nonempty inputs")
    inputs: list[FactRef] = []
    for index, raw in enumerate(raw_inputs):
        try:
            item = _record(raw, _FUSION_INPUT_FIELDS, "Physical input")
            inputs.append(
                FactRef(
                    _string(item["fact_type"], "Physical input fact type", "/fact_type"),
                    _location(item["where"], "/where"),
                )
            )
        except StagingFailure as failure:
            raise failure.prefix(f"/inputs/{index}") from failure
    try:
        raw_stability = _record(row["stability"], _FUSION_STABILITY_FIELDS, "Fusion stability")
    except StagingFailure as failure:
        raise failure.prefix("/stability") from failure

    def window(name: str) -> Window | None:
        seconds = raw_stability[name]
        if seconds is None:
            return None
        path = f"/stability/{name}"
        if type(seconds) not in (int, float):
            raise StagingFailure("invalid_type", path, "Fusion stability duration needs a number")
        try:
            return Window(validate_duration(seconds))
        except ValueError as error:
            raise StagingFailure(
                "out_of_range", path, "Fusion stability duration must be positive", {"min": 0}
            ) from error

    configuration = row["configuration"]
    if type(configuration) is not dict:
        raise StagingFailure(
            "invalid_type", "/configuration", "Physical Fusion needs a formula configuration"
        )
    return FusionRule(
        _string(row["fusion_id"], "Fusion id", "/fusion_id"),
        tuple(inputs),
        FormulaStrategy("physical_evidence.weighted_evidence", configuration),
        "occupancy.physical",
        _location(row["where"], "/where"),
        Stability(window("to_true"), window("to_false"), window("unavailable_grace")),
    )


def decode_change_set(change_set: object, *, target_edit: object | None = None) -> DecodedChangeSet:
    """Decode the supported Layer-2 additions once before HA snapshot staging."""
    if target_edit is not None and (
        type(change_set) is not dict or type(change_set.get("edits")) is not list
    ):
        raise StagingFailure("required", None, "Edit validation needs the session change set")
    envelope = _record(
        change_set, frozenset({"base_composed_generation_id", "edits"}), "Change set"
    )
    if envelope["base_composed_generation_id"] is not None:
        raise StagingFailure("conflict", None, "First-install change set base must be null")
    raw_edits = envelope["edits"]
    if type(raw_edits) is not list:
        raise StagingFailure("invalid_type", None, "Change set edits need an array")
    if target_edit is not None and target_edit not in raw_edits:
        raise StagingFailure(
            "unknown_reference", None, "Edited object is absent from the session change set"
        )
    rooms: list[Room] = []
    openings: list[Opening] = []
    sensors: list[SensorDefinition] = []
    fusions: list[FusionRule] = []
    actuators: list[ActuatorDefinition] = []
    persons: list[Person] = []
    keys: list[tuple[str, str, str]] = []
    changes: list[dict[str, object]] = []
    layer5_edits: list[dict[str, object]] = []
    for raw_edit in raw_edits:
        try:
            edit = _record(raw_edit, _EDIT_FIELDS, "Edit")
            if edit["owner_layer"] not in ("layer2", "layer5") or edit["operation"] != "add":
                raise StagingFailure(
                    "unsupported",
                    None,
                    "First-install change set accepts Layer-2 or Layer-5 additions",
                )
            if edit["expected_fingerprint"] is not None:
                raise StagingFailure("invalid_value", None, "An add has no expected fingerprint")
            kind = _string(edit["object_kind"], "Object kind")
            object_id = _string(edit["object_id"], "Object id")
            layer = _string(edit["owner_layer"], "Owner layer")
            keys.append((layer, kind, object_id))
            if layer == "layer5":
                if kind not in ("reaction", "guard_profile"):
                    raise StagingFailure(
                        "unsupported", None, "First-install Layer-5 edit kind is not supported"
                    )
                if type(edit["payload"]) is not dict:
                    raise StagingFailure(
                        "invalid_type", None, "Layer-5 edit payload needs an object"
                    )
                layer5_edits.append(edit)
            elif kind == "room":
                rooms.append(room_from_edit(raw_edit))
            elif kind == "opening":
                opening = _opening(edit["payload"])
                if opening.opening_id != object_id:
                    raise StagingFailure(
                        "conflict", "/opening_id", "Opening edit id differs from its definition"
                    )
                openings.append(opening)
            elif kind == "sensor":
                sensor = _sensor(edit["payload"])
                if sensor.sensor_id != object_id:
                    raise StagingFailure(
                        "conflict", "/sensor_id", "Sensor edit id differs from its definition"
                    )
                sensors.append(sensor)
            elif kind == "fusion_rule":
                fusion = _physical_fusion(edit["payload"])
                if fusion.fusion_id != object_id:
                    raise StagingFailure(
                        "conflict", "/fusion_id", "Fusion edit id differs from its definition"
                    )
                fusions.append(fusion)
            elif kind == "actuator":
                actuator = _actuator(edit["payload"])
                if actuator.actuator_id != object_id:
                    raise StagingFailure(
                        "conflict", "/actuator_id", "Actuator edit id differs from its definition"
                    )
                actuators.append(actuator)
            elif kind == "person":
                person = _person(edit["payload"])
                if person.ha_person_id != object_id:
                    raise StagingFailure(
                        "conflict", "/ha_person_id", "Person edit id differs from its definition"
                    )
                persons.append(person)
            else:
                raise StagingFailure(
                    "unsupported", None, "First-install edit kind is not yet supported"
                )
        except StagingFailure as failure:
            raise failure.bind_edit(raw_edit) from failure
        changes.append(
            object_diff(edit["owner_layer"], kind, object_id, "add", None, edit["payload"])
        )
    canonical_keys = sorted(set(keys))
    if keys != canonical_keys:
        order_failure = StagingFailure(
            "duplicate", None, "Change set edits need canonical unique order"
        )
        offending = next(
            (
                index
                for index, key in enumerate(keys)
                if index >= len(canonical_keys) or key != canonical_keys[index]
            ),
            0,
        )
        raise order_failure.bind_edit(raw_edits[offending])
    digest = fingerprint_change_set(envelope)
    definitions = RegistryDefinitions(
        tuple(rooms),
        (),
        (),
        tuple(openings),
        tuple(persons),
        tuple(sensors),
        tuple(fusions),
        tuple(actuators),
        (),
        GuestStayDefaults(()),
    )
    return DecodedChangeSet(f"layer2-{digest}", definitions, tuple(changes), tuple(layer5_edits))


def stage_change_set(decoded: DecodedChangeSet, snapshot: RegistryHASnapshot) -> RegistryCandidate:
    """Stage the decoded candidate against one frozen HA snapshot."""
    return stage_core_registry_candidate(
        decoded.generation_id,
        decoded.definitions,
        snapshot,
        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
        core_unit_registry=build_initial_core_unit_registry(),
    )
