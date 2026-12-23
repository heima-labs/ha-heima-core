"""Typed restart decode for numeric and bucket Layer-2 Sensors."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from ..runtime.numeric_interpretation import (
    Bucket,
    BucketInterpretation,
    CoreUnitConversionRegistry,
    NumericInterpretation,
    StagedQuantitativeUnitContract,
    UnitConversionRef,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)
from ..runtime.read_binding_inventory import StateReadBinding
from ..runtime.registry_candidate import RegistryDefinitions
from ..runtime.sensor_input_staging import StagedSensorInput, stage_sensor_input
from ..runtime.sensor_staging import (
    PhysicalEvidenceAdmission,
    PhysicalEvidenceVacancy,
    RecoveryObservation,
    SensorDefinition,
)
from .decode_layer2_mapping_sensor import _location, _read, _record, _window
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedQuantitativeSensors:
    sensors: tuple[SensorDefinition, ...]


def _interpretation(value: object) -> NumericInterpretation | BucketInterpretation:
    if type(value) is not dict:
        raise ValueError("Quantitative Sensor archive needs a tagged interpretation")
    kind = value.get("$type")
    if kind == f"{NumericInterpretation.__module__}.{NumericInterpretation.__qualname__}":
        _record(value, NumericInterpretation, set())
        return NumericInterpretation()
    if kind != f"{BucketInterpretation.__module__}.{BucketInterpretation.__qualname__}":
        raise ValueError("Quantitative Sensor archive has an unknown interpretation")
    row = _record(value, BucketInterpretation, {"buckets"})
    if type(row["buckets"]) is not list:
        raise ValueError("Bucket archive needs an ordered bucket array")
    buckets = []
    for item in row["buckets"]:
        bucket = _record(item, Bucket, {"label", "upper_bound"})
        buckets.append(
            Bucket(cast(str, bucket["label"]), cast(float | None, bucket["upper_bound"]))
        )
    return stage_bucket_interpretation(tuple(buckets))


def _unit(value: object, registry: CoreUnitConversionRegistry) -> StagedQuantitativeUnitContract:
    row = _record(
        value,
        StagedQuantitativeUnitContract,
        {"source_unit", "canonical_unit", "source_unit_authority", "conversion_ref"},
    )
    raw_ref = row["conversion_ref"]
    ref = None
    if raw_ref is not None:
        fields = _record(raw_ref, UnitConversionRef, {"conversion_id", "version"})
        ref = UnitConversionRef(cast(str, fields["conversion_id"]), cast(str, fields["version"]))
    return stage_quantitative_unit_contract(
        source_unit=cast(str, row["source_unit"]),
        canonical_unit=cast(str, row["canonical_unit"]),
        source_unit_authority=cast(str, row["source_unit_authority"]),  # type: ignore[arg-type]
        conversion_ref=ref,
        registry=registry,
    )


def _input(
    value: object, registry: CoreUnitConversionRegistry, source_units: Mapping[str, str]
) -> StagedSensorInput:
    row = _record(
        value,
        StagedSensorInput,
        {"read", "interpretation", "unit_contract", "expected_unit"},
    )
    read = _read(row["read"])
    unit = _unit(row["unit_contract"], registry)
    binding = read.binding
    staged_source_unit = (
        source_units.get(binding.entity_id)
        if type(binding) is StateReadBinding and unit.source_unit_authority == "ha_state_metadata"
        else None
    )
    return stage_sensor_input(
        read,
        _interpretation(row["interpretation"]),
        unit_contract=unit,
        expected_unit=cast(str | None, row["expected_unit"]),
        staged_source_unit=staged_source_unit,
    )


def _bounds(value: object) -> tuple[float, float] | None:
    if value is None:
        return None
    if type(value) is not list or len(value) != 2:
        raise ValueError("Numeric Sensor archive needs two bounds")
    return cast(tuple[float, float], tuple(value))


def _sensor(
    value: object, registry: CoreUnitConversionRegistry, source_units: Mapping[str, str]
) -> SensorDefinition:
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
    return SensorDefinition(
        sensor_input=_input(row["sensor_input"], registry, source_units),
        where=_location(row["where"]),
        fact_type=cast(str, row["fact_type"]),
        device_id=cast(str | None, row["device_id"]),
        related_opening_id=cast(str | None, row["related_opening_id"]),
        max_source_age=_window(row["max_source_age"]),
        numeric_bounds=_bounds(row["numeric_bounds"]),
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


def decode_layer2_quantitative_sensors(
    archive: Layer2DefinitionArchive,
    registry: CoreUnitConversionRegistry,
    *,
    staged_source_units: Mapping[str, str],
) -> DecodedQuantitativeSensors:
    """Rebuild quantitative Sensors against current core conversions and HA units."""
    if type(archive) is not Layer2DefinitionArchive:
        raise TypeError("Quantitative restart needs a Layer-2 archive")
    if type(registry) is not CoreUnitConversionRegistry:
        raise TypeError("Quantitative restart needs a frozen core unit registry")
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
    if type(row["sensors"]) is not list:
        raise ValueError("Quantitative Sensor archive has an invalid inventory")
    return DecodedQuantitativeSensors(
        tuple(_sensor(item, registry, staged_source_units) for item in row["sensors"])
    )
