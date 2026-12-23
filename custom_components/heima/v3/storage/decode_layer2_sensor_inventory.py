"""Preserve mixed Sensor order while decoding supported archive variants."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ..runtime.calendar_interpretation import CalendarInterpretation
from ..runtime.mapping_interpretation import MappingInterpretation
from ..runtime.numeric_interpretation import (
    BucketInterpretation,
    CoreUnitConversionRegistry,
    NumericInterpretation,
)
from ..runtime.read_binding_inventory import StateReadBinding
from ..runtime.registry_candidate import RegistryDefinitions
from ..runtime.sensor_input_staging import StagedSensorInput
from ..runtime.sensor_staging import SensorDefinition
from .decode_layer2_calendar_sensor import decode_layer2_calendar_sensor
from .decode_layer2_mapping_sensor import _read, _record
from .decode_layer2_mapping_sensor import _sensor as _mapping_sensor
from .decode_layer2_quantitative_sensor import _sensor as _quantitative_sensor
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedSensorInventory:
    sensors: tuple[SensorDefinition, ...]


def decode_layer2_sensor_inventory(
    archive: Layer2DefinitionArchive,
    *,
    unit_registry: CoreUnitConversionRegistry | None = None,
    staged_source_units: Mapping[str, str] | None = None,
) -> DecodedSensorInventory:
    """Decode Mapping/Numeric/Bucket/Calendar Sensors; reject other variants."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Sensor restart needs a Layer-2 archive")
    root = cast(dict[str, object], _decode(archive.definitions_bytes))
    definition_fields = cast(dict[str, object], root["$fields"])
    row = _record(
        root,
        RegistryDefinitions,
        {
            "rooms",
            "zones",
            "zone_roles",
            "openings",
            "persons",
            "sensors",
            "fusions",
            "actuators",
            "declared_context_sources",
            "guest_stay_defaults",
        }
        | ({"generated_stability"} if "generated_stability" in definition_fields else set())
        | ({"person_sources"} if "person_sources" in definition_fields else set())
        | ({"actuator_defaults"} if "actuator_defaults" in definition_fields else set())
        | ({"inventory_snapshot"} if "inventory_snapshot" in definition_fields else set())
        | ({"derivation_answers"} if "derivation_answers" in definition_fields else set())
        | ({"reconciliation_holds"} if "reconciliation_holds" in definition_fields else set())
        | ({"derivation_exclusions"} if "derivation_exclusions" in definition_fields else set()),
    )
    raw_sensors = row["sensors"]
    if type(raw_sensors) is not list:
        raise ValueError("Sensor archive has an invalid inventory")
    sensors: list[SensorDefinition] = []
    for item in raw_sensors:
        fields = _record(
            item,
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
        input_fields = _record(
            fields["sensor_input"],
            StagedSensorInput,
            {"read", "interpretation", "unit_contract", "expected_unit"},
        )
        interpretation = input_fields["interpretation"]
        if type(interpretation) is not dict:
            raise ValueError("Sensor archive needs a tagged interpretation")
        kind = interpretation.get("$type")
        if kind == f"{MappingInterpretation.__module__}.{MappingInterpretation.__qualname__}":
            sensors.append(_mapping_sensor(item))
        elif kind == f"{CalendarInterpretation.__module__}.{CalendarInterpretation.__qualname__}":
            sensors.append(decode_layer2_calendar_sensor(item))
        elif kind in (
            f"{NumericInterpretation.__module__}.{NumericInterpretation.__qualname__}",
            f"{BucketInterpretation.__module__}.{BucketInterpretation.__qualname__}",
        ):
            if type(unit_registry) is not CoreUnitConversionRegistry or staged_source_units is None:
                raise ValueError(
                    "Quantitative Sensor restart needs core units and HA unit snapshot"
                )
            sensors.append(_quantitative_sensor(item, unit_registry, staged_source_units))
        else:
            raise ValueError("Sensor archive has an unsupported interpretation")
    return DecodedSensorInventory(tuple(sensors))


def archived_state_source_units(archive: Layer2DefinitionArchive) -> Mapping[str, str]:
    """First restart pass: the source unit each archived HA-state quantitative Sensor expects.

    These units only let the archive decode before the HA snapshot exists; the restage then
    decodes again against the live snapshot units, which must match (L2 §3.3).
    """
    root = cast(dict[str, object], _decode(archive.definitions_bytes))
    definition_fields = cast(dict[str, object], root["$fields"])
    row = _record(
        root,
        RegistryDefinitions,
        set(RegistryDefinitions.__dataclass_fields__)
        - (set() if "generated_stability" in definition_fields else {"generated_stability"})
        - (set() if "person_sources" in definition_fields else {"person_sources"})
        - (set() if "actuator_defaults" in definition_fields else {"actuator_defaults"})
        - (set() if "inventory_snapshot" in definition_fields else {"inventory_snapshot"})
        - (set() if "derivation_answers" in definition_fields else {"derivation_answers"})
        - (set() if "reconciliation_holds" in definition_fields else {"reconciliation_holds"})
        - (set() if "derivation_exclusions" in definition_fields else {"derivation_exclusions"}),
    )
    units: dict[str, str] = {}
    for item in cast(list[object], row["sensors"]):
        fields = _record(item, SensorDefinition, set(SensorDefinition.__dataclass_fields__))
        source = _record(
            fields["sensor_input"],
            StagedSensorInput,
            {"read", "interpretation", "unit_contract", "expected_unit"},
        )
        binding = _read(source["read"]).binding
        if source["unit_contract"] is not None and isinstance(binding, StateReadBinding):
            units[binding.entity_id] = cast(str, source["expected_unit"])
    return units
