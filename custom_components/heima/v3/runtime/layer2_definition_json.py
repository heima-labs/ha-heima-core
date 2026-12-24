"""Layer-8 JSON image of the administrator-authored Layer-2 dataclasses."""

from dataclasses import dataclass
from typing import Literal, cast

from ..contracts.location import Location
from ..contracts.payloads import PreparedPayload
from ..contracts.timing import Window
from .actuator_staging import ActuatorDefaults, ActuatorDefinition
from .core_formula_bootstrap import build_initial_core_unit_registry
from .definition_codec import (
    _BucketInterpretation,
    _fail,
    _MappingInterpretation,
    decode_definition,
    encode_definition,
)
from .fusion_staging import FusionRule
from .mapping_interpretation import (
    NO_DEFAULT,
    MappingInterpretation,
)
from .numeric_interpretation import (
    BucketInterpretation,
    NumericInterpretation,
    UnitConversionRef,
    stage_quantitative_unit_contract,
)
from .person_staging import Person
from .read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from .room_staging import Room
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition
from .staging_error import StagingFailure
from .topology_staging import Opening
from .zone_staging import Zone


@dataclass(frozen=True)
class _UnitContract:
    source_unit: str
    canonical_unit: str
    source_unit_authority: Literal["ha_state_metadata", "declared_attribute_contract"]
    conversion_ref: UnitConversionRef | None


@dataclass(frozen=True)
class _Sensor:
    sensor_id: str
    binding: StateReadBinding | AttributeReadBinding
    where: Location
    fact_type: str
    interpretation: _MappingInterpretation | NumericInterpretation | _BucketInterpretation
    device_id: str | None
    related_opening_id: str | None
    unit: str | None
    unit_contract: _UnitContract | None
    max_source_age: Window | None
    numeric_bounds: tuple[float, float] | None
    expected_device_class: str | None
    expected_state_class: str | None
    reliability: float
    physical_evidence_admission: Literal["immediate", "corroborating"] | None
    physical_evidence_vacancy: Literal["required", "sufficient"] | None
    recovery_observation: Literal["none", "observed", "power_evidence"]
    correlation_group: str | None
    display_name: str | None


_KINDS = {
    "room": Room,
    "opening": Opening,
    "zone": Zone,
    "sensor": _Sensor,
    "fusion_rule": FusionRule,
    "actuator": ActuatorDefinition,
    "actuator_defaults": ActuatorDefaults,
    "person": Person,
}


def _sensor_spec(sensor: SensorDefinition) -> _Sensor:
    source = sensor.sensor_input
    unit = source.unit_contract
    contract = (
        None
        if unit is None
        else _UnitContract(
            unit.source_unit,
            unit.canonical_unit,
            unit.source_unit_authority,
            unit.conversion_ref,
        )
    )
    interpretation = source.interpretation
    if type(interpretation) is MappingInterpretation:
        mapping = interpretation
        fallback = mapping.default
        interpretation_spec: (
            _MappingInterpretation | NumericInterpretation | _BucketInterpretation
        ) = _MappingInterpretation(
            {key: cast(bool | str, item.value) for key, item in mapping.mapping.items()},
            NO_DEFAULT
            if fallback is NO_DEFAULT
            else cast(bool | str, cast(PreparedPayload, fallback).value),
        )
    elif type(interpretation) is BucketInterpretation:
        interpretation_spec = _BucketInterpretation(interpretation.buckets)
    else:
        interpretation_spec = cast(NumericInterpretation, interpretation)
    return _Sensor(
        sensor.sensor_id,
        cast(StateReadBinding | AttributeReadBinding, source.read.binding),
        sensor.where,
        sensor.fact_type,
        interpretation_spec,
        sensor.device_id,
        sensor.related_opening_id,
        source.expected_unit,
        contract,
        sensor.max_source_age,
        sensor.numeric_bounds,
        sensor.expected_device_class,
        sensor.expected_state_class,
        sensor.reliability,
        sensor.physical_evidence_admission,
        sensor.physical_evidence_vacancy,
        sensor.recovery_observation,
        sensor.correlation_group,
        sensor.display_name,
    )


def encode_layer2_definition(kind: str, value: object) -> dict[str, object]:
    """Project one staged object to the spec's editable JSON definition."""
    source = _sensor_spec(cast(SensorDefinition, value)) if kind == "sensor" else value
    return cast(dict[str, object], encode_definition(source))


def decode_layer2_definition(kind: str, value: object) -> object:
    """Validate every declared field and stage the internal Sensor representation."""
    if kind not in _KINDS:
        raise _fail("unsupported", "/object_kind")
    spec = decode_definition(value, _KINDS[kind], "")
    if kind != "sensor":
        return spec
    sensor = cast(_Sensor, spec)
    contract = sensor.unit_contract
    staged = None
    if contract is not None:
        try:
            staged = stage_quantitative_unit_contract(
                source_unit=contract.source_unit,
                canonical_unit=contract.canonical_unit,
                source_unit_authority=contract.source_unit_authority,
                conversion_ref=contract.conversion_ref,
                registry=build_initial_core_unit_registry(),
            )
        except (TypeError, ValueError) as error:
            raise StagingFailure("invalid_value", "/unit_contract", str(error)) from error
    try:
        source = stage_sensor_input(
            StagedSensorRead(sensor.sensor_id, sensor.binding),
            cast(
                MappingInterpretation | NumericInterpretation | BucketInterpretation,
                sensor.interpretation,
            ),
            unit_contract=staged,
            expected_unit=sensor.unit,
            staged_source_unit=sensor.unit,
        )
        return SensorDefinition(
            source,
            sensor.where,
            sensor.fact_type,
            sensor.device_id,
            sensor.related_opening_id,
            sensor.max_source_age,
            sensor.numeric_bounds,
            sensor.expected_device_class,
            sensor.expected_state_class,
            sensor.reliability,
            sensor.physical_evidence_admission,
            sensor.recovery_observation,
            sensor.correlation_group,
            sensor.display_name,
            sensor.physical_evidence_vacancy,
        )
    except (TypeError, ValueError) as error:
        if isinstance(error, StagingFailure):
            raise
        raise StagingFailure("invalid_value", None, str(error)) from error
