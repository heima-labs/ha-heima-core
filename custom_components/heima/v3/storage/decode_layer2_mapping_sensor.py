"""Typed restart decode for Layer-2 Sensors with exact mapping interpretation."""

from dataclasses import dataclass
from typing import cast

from ..contracts.location import Location, ScopeKind
from ..contracts.timing import Window
from ..runtime.mapping_interpretation import (
    NO_DEFAULT,
    MappingInterpretation,
    NoDefault,
    stage_mapping_interpretation,
)
from ..runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    ReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from ..runtime.registry_candidate import RegistryDefinitions
from ..runtime.sensor_input_staging import StagedSensorInput, stage_sensor_input
from ..runtime.sensor_staging import (
    PhysicalEvidenceAdmission,
    PhysicalEvidenceVacancy,
    RecoveryObservation,
    SensorDefinition,
)
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedMappingSensors:
    sensors: tuple[SensorDefinition, ...]


def _record(value: object, kind: type[object], names: set[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Sensor archive item needs a tagged record")
    if value["$type"] != f"{kind.__module__}.{kind.__qualname__}":
        raise ValueError("Sensor archive item has an unknown type")
    row = value["$fields"]
    if (
        kind is SensorDefinition
        and isinstance(row, dict)
        and row.keys() == names - {"physical_evidence_vacancy"}
    ):
        return {**row, "physical_evidence_vacancy": None}
    if type(row) is not dict or row.keys() != names:
        raise ValueError("Sensor archive item has an unknown field set")
    return cast(dict[str, object], row)


def _prepared(value: object) -> bool | str:
    if (
        type(value) is not dict
        or value.keys() != {"$type", "value"}
        or value["$type"] != "PreparedPayload"
    ):
        raise ValueError("Sensor archive mapping needs prepared values")
    output = value["value"]
    if type(output) not in (bool, str):
        raise ValueError("Sensor archive mapping has an invalid CA4-154 output")
    return cast(bool | str, output)


def _interpretation(value: object) -> MappingInterpretation:
    row = _record(value, MappingInterpretation, {"mapping", "default"})
    raw_map = row["mapping"]
    if type(raw_map) is not dict or raw_map.keys() != {"$map"} or type(raw_map["$map"]) is not list:
        raise ValueError("Sensor archive mapping needs canonical pairs")
    mapping: dict[str, bool | str] = {}
    for pair in raw_map["$map"]:
        if type(pair) is not list or len(pair) != 2 or type(pair[0]) is not str:
            raise ValueError("Sensor archive mapping needs string pairs")
        if pair[0] in mapping:
            raise ValueError("Sensor archive mapping has duplicate keys")
        mapping[pair[0]] = _prepared(pair[1])
    raw_default = row["default"]
    if type(raw_default) is dict and raw_default == {
        "$type": f"{NoDefault.__module__}.{NoDefault.__qualname__}",
        "$fields": {},
    }:
        default: bool | str | NoDefault = NO_DEFAULT
    else:
        default = _prepared(raw_default)
    return stage_mapping_interpretation(mapping, default=default)


def _read(value: object) -> StagedSensorRead:
    row = _record(value, StagedSensorRead, {"sensor_id", "binding"})
    raw_binding = row["binding"]
    if type(raw_binding) is not dict:
        raise ValueError("Sensor archive needs a read binding")
    kind = raw_binding.get("$type")
    if kind == f"{StateReadBinding.__module__}.{StateReadBinding.__qualname__}":
        fields = _record(raw_binding, StateReadBinding, {"entity_id", "source"})
        if fields["source"] != "state":
            raise ValueError("Sensor archive state binding has an unknown source")
        binding: ReadBinding = StateReadBinding(cast(str, fields["entity_id"]))
    elif kind == f"{AttributeReadBinding.__module__}.{AttributeReadBinding.__qualname__}":
        fields = _record(raw_binding, AttributeReadBinding, {"entity_id", "attribute", "source"})
        if fields["source"] != "attribute":
            raise ValueError("Sensor archive attribute binding has an unknown source")
        binding = AttributeReadBinding(
            cast(str, fields["entity_id"]), cast(str, fields["attribute"])
        )
    elif kind == f"{CalendarWindowReadBinding.__module__}.{CalendarWindowReadBinding.__qualname__}":
        fields = _record(raw_binding, CalendarWindowReadBinding, {"entity_id", "source"})
        if fields["source"] != "calendar_windows":
            raise ValueError("Sensor archive calendar binding has an unknown source")
        binding = CalendarWindowReadBinding(cast(str, fields["entity_id"]))
    else:
        raise ValueError("Sensor archive has an unsupported read binding")
    return StagedSensorRead(cast(str, row["sensor_id"]), binding)


def _input(value: object) -> StagedSensorInput:
    row = _record(
        value, StagedSensorInput, {"read", "interpretation", "unit_contract", "expected_unit"}
    )
    if row["unit_contract"] is not None:
        raise ValueError("Mapping Sensor archive cannot carry a unit contract")
    return stage_sensor_input(
        _read(row["read"]),
        _interpretation(row["interpretation"]),
        expected_unit=cast(str | None, row["expected_unit"]),
    )


def _location(value: object) -> Location:
    row = _record(value, Location, {"scope", "room_id", "zone_id", "room_ids"})
    raw_ids = row["room_ids"]
    room_ids: frozenset[str] | None = None
    if raw_ids is not None:
        if (
            type(raw_ids) is not dict
            or raw_ids.keys() != {"$set"}
            or type(raw_ids["$set"]) is not list
        ):
            raise ValueError("Sensor Location needs a tagged room set")
        ids = raw_ids["$set"]
        if any(type(item) is not str for item in ids) or ids != sorted(set(ids)):
            raise ValueError("Sensor Location needs canonical unique room ids")
        room_ids = frozenset(cast(list[str], ids))
    return Location(
        cast(ScopeKind, row["scope"]),
        cast(str | None, row["room_id"]),
        cast(str | None, row["zone_id"]),
        room_ids,
    )


def _window(value: object) -> Window | None:
    if value is None:
        return None
    row = _record(value, Window, {"seconds"})
    return Window(cast(float, row["seconds"]))


def _sensor(value: object) -> SensorDefinition:
    row = _record(
        value,
        SensorDefinition,
        {
            "sensor_input",
            "where",
            "fact_type",
            "device_id",
            "related_opening_id",
            "max_source_age",
            "numeric_bounds",
            "expected_device_class",
            "expected_state_class",
            "reliability",
            "physical_evidence_admission",
            "physical_evidence_vacancy",
            "recovery_observation",
            "correlation_group",
            "display_name",
        },
    )
    if row["numeric_bounds"] is not None:
        raise ValueError("Mapping Sensor archive cannot carry numeric bounds")
    return SensorDefinition(
        sensor_input=_input(row["sensor_input"]),
        where=_location(row["where"]),
        fact_type=cast(str, row["fact_type"]),
        device_id=cast(str | None, row["device_id"]),
        related_opening_id=cast(str | None, row["related_opening_id"]),
        max_source_age=_window(row["max_source_age"]),
        expected_device_class=cast(str | None, row["expected_device_class"]),
        expected_state_class=cast(str | None, row["expected_state_class"]),
        reliability=cast(float, row["reliability"]),
        physical_evidence_admission=cast(
            PhysicalEvidenceAdmission | None, row["physical_evidence_admission"]
        ),
        physical_evidence_vacancy=cast(
            PhysicalEvidenceVacancy | None, row["physical_evidence_vacancy"]
        ),
        recovery_observation=cast(RecoveryObservation, row["recovery_observation"]),
        correlation_group=cast(str | None, row["correlation_group"]),
        display_name=cast(str | None, row["display_name"]),
    )


def decode_layer2_mapping_sensors(archive: Layer2DefinitionArchive) -> DecodedMappingSensors:
    """Rebuild mapping Sensors; fresh candidate staging must validate HA bindings."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Sensor restart decode needs a Layer-2 archive")
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or root.keys() != {"$type", "$fields"}:
        raise ValueError("Sensor archive has an unknown definition wrapper")
    if root["$type"] != f"{RegistryDefinitions.__module__}.{RegistryDefinitions.__qualname__}":
        raise ValueError("Sensor archive has an unknown definition type")
    inventories = root["$fields"]
    if type(inventories) is not dict or type(inventories.get("sensors")) is not list:
        raise ValueError("Sensor archive has an invalid inventory")
    return DecodedMappingSensors(tuple(_sensor(item) for item in inventories["sensors"]))
