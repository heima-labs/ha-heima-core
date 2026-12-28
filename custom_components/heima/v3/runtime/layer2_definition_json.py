"""Layer-8 JSON image of the administrator-authored Layer-2 dataclasses."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, cast

from ..contracts.location import Location
from ..contracts.payloads import PreparedPayload
from ..contracts.timing import Window
from .actuator_staging import ActuatorDefaults, ActuatorDefinition
from .calendar_interpretation import (
    CalendarInterpretation,
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from .core_formula_bootstrap import build_initial_core_unit_registry
from .declared_context_staging import DeclaredContextCalendarSource, GuestStayDefaults
from .definition_codec import (
    _BucketInterpretation,
    _fail,
    _MappingInterpretation,
    _pointer,
    decode_definition,
    encode_definition,
)
from .fusion_staging import FusionRule, Stability
from .ha_inventory_snapshot import (
    DERIVATION_SOURCES,
    DerivationAnswer,
    DerivationExclusion,
    HaInventorySnapshot,
    ReconciliationHold,
)
from .mapping_interpretation import (
    NO_DEFAULT,
    MappingInterpretation,
)
from .numeric_interpretation import (
    BucketInterpretation,
    CoreUnitConversionRegistry,
    NumericInterpretation,
    StagedQuantitativeUnitContract,
    UnitConversionRef,
    stage_quantitative_unit_contract,
)
from .person_producers import HAPersonSource
from .person_staging import Person
from .read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from .room_staging import Room
from .sensor_input_staging import stage_sensor_input
from .sensor_staging import SensorDefinition
from .staging_error import StagingFailure
from .topology_staging import Opening
from .zone_staging import Zone, ZoneRoleBinding


@dataclass(frozen=True)
class _CalendarInterpretation:
    keywords: dict[str, tuple[str, ...]]
    priority_order: tuple[str, ...]


@dataclass(frozen=True)
class _UnitContract:
    source_unit: str
    canonical_unit: str
    source_unit_authority: Literal["ha_state_metadata", "declared_attribute_contract"]
    conversion_ref: UnitConversionRef | None


@dataclass(frozen=True)
class _Sensor:
    sensor_id: str
    binding: StateReadBinding | AttributeReadBinding | CalendarWindowReadBinding
    where: Location
    fact_type: str
    interpretation: (
        _MappingInterpretation
        | NumericInterpretation
        | _BucketInterpretation
        | _CalendarInterpretation
    )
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
    "zone_role_binding": ZoneRoleBinding,
    "declared_context_source": DeclaredContextCalendarSource,
    "guest_stay_defaults": GuestStayDefaults,
    "derivation_exclusion": DerivationExclusion,
    "reconciliation_hold": ReconciliationHold,
    "derivation_answer": DerivationAnswer,
}

_INPUTS = {
    "inventory_snapshot": HaInventorySnapshot,
    "person_sources": tuple[HAPersonSource, ...],
    "generated_stability": dict[str, Stability],
}


def _ordered_unique(values: tuple[str, ...], path: str) -> None:
    previous = ""
    for index, value in enumerate(values):
        if value <= previous:
            raise _fail("invalid_value", _pointer(path, str(index)))
        previous = value


def _check_inventory(snapshot: HaInventorySnapshot) -> None:
    for name in ("areas", "floors", "devices", "persons"):
        pairs = getattr(snapshot, name)
        _ordered_unique(tuple(key for key, _ in pairs), "/" + name)
    _ordered_unique(tuple(item.entity_id for item in snapshot.entities), "/entities")


def _check_person_sources(sources: tuple[HAPersonSource, ...]) -> None:
    _ordered_unique(tuple(item.ha_person_id for item in sources), "")


def _check_kind(kind: str, spec: object) -> None:
    if kind == "derivation_answer":
        answer = cast(DerivationAnswer, spec)
        if answer.key.source != "ha_area":
            raise _fail("invalid_value", "/key/source")
        for pointer in answer.values:
            if pointer not in ("/display_name", "/floor", "/enclosure"):
                raise _fail("invalid_value", _pointer("/values", pointer))
    elif kind == "derivation_exclusion":
        key = cast(DerivationExclusion, spec).key
        if key.source not in DERIVATION_SOURCES:
            raise _fail("invalid_value", "/key/source")
        if not key.source_id:
            raise _fail("invalid_value", "/key/source_id")
    elif kind == "reconciliation_hold":
        hold = cast(ReconciliationHold, spec)
        for invalid, path in (
            (hold.object_kind != "room", "/object_kind"),
            (not hold.object_id, "/object_id"),
            (hold.cause != "staging_error", "/cause"),
            (bool(hold.consumers), "/consumers"),
        ):
            if invalid:
                raise _fail("invalid_value", path)
        if hold.held_definition is not None:
            try:
                room = cast(Room, decode_layer2_definition("room", hold.held_definition))
            except StagingFailure as error:
                raise error.prefix("/held_definition") from error
            if room.room_id != hold.object_id:
                raise _fail("invalid_value", "/held_definition/room_id")


def encode_layer2_input(name: str, value: object) -> object:
    if name not in _INPUTS:
        raise _fail("unsupported", "/inputs")
    return encode_definition(value)


def decode_layer2_input(name: str, value: object) -> object:
    if name not in _INPUTS:
        raise _fail("unsupported", "/inputs")
    decoded = decode_definition(value, _INPUTS[name], "")
    if name == "inventory_snapshot":
        _check_inventory(cast(HaInventorySnapshot, decoded))
    elif name == "person_sources":
        _check_person_sources(cast(tuple[HAPersonSource, ...], decoded))
    return decoded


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
            _MappingInterpretation
            | NumericInterpretation
            | _BucketInterpretation
            | _CalendarInterpretation
        ) = _MappingInterpretation(
            {key: cast(bool | str, item.value) for key, item in mapping.mapping.items()},
            NO_DEFAULT
            if fallback is NO_DEFAULT
            else cast(bool | str, cast(PreparedPayload, fallback).value),
        )
    elif type(interpretation) is BucketInterpretation:
        interpretation_spec = _BucketInterpretation(interpretation.buckets)
    elif type(interpretation) is CalendarInterpretation:
        interpretation_spec = _CalendarInterpretation(
            dict(interpretation.classifier.keywords), interpretation.classifier.priority_order
        )
    else:
        interpretation_spec = cast(NumericInterpretation, interpretation)
    return _Sensor(
        sensor.sensor_id,
        source.read.binding,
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


def _staged_source_unit(
    sensor: _Sensor,
    contract: StagedQuantitativeUnitContract | None,
    staged_source_units: Mapping[str, str] | None,
) -> str | None:
    if staged_source_units is None:
        return sensor.unit
    binding = sensor.binding
    if (
        isinstance(binding, StateReadBinding)
        and contract is not None
        and contract.source_unit_authority == "ha_state_metadata"
    ):
        return staged_source_units.get(binding.entity_id)
    return None


def decode_layer2_definition(
    kind: str,
    value: object,
    *,
    staged_source_units: Mapping[str, str] | None = None,
    unit_registry: CoreUnitConversionRegistry | None = None,
) -> object:
    """Validate every declared field and stage the internal Sensor representation."""
    if kind not in _KINDS:
        raise _fail("unsupported", "/object_kind")
    spec = decode_definition(value, _KINDS[kind], "")
    if kind != "sensor":
        _check_kind(kind, spec)
        return spec
    sensor = cast(_Sensor, spec)
    interpretation: (
        _MappingInterpretation
        | NumericInterpretation
        | _BucketInterpretation
        | _CalendarInterpretation
        | CalendarInterpretation
    ) = sensor.interpretation
    if type(interpretation) is _CalendarInterpretation:
        try:
            interpretation = stage_calendar_interpretation(
                stage_keyword_classifier(
                    {key: list(words) for key, words in interpretation.keywords.items()},
                    list(interpretation.priority_order),
                )
            )
        except (TypeError, ValueError) as error:
            raise _fail("invalid_value", "/interpretation") from error
    contract = sensor.unit_contract
    staged = None
    if contract is not None:
        try:
            staged = stage_quantitative_unit_contract(
                source_unit=contract.source_unit,
                canonical_unit=contract.canonical_unit,
                source_unit_authority=contract.source_unit_authority,
                conversion_ref=contract.conversion_ref,
                registry=unit_registry
                if unit_registry is not None
                else build_initial_core_unit_registry(),
            )
        except (TypeError, ValueError) as error:
            raise StagingFailure("invalid_value", "/unit_contract", str(error)) from error
    try:
        source = stage_sensor_input(
            StagedSensorRead(sensor.sensor_id, sensor.binding),
            cast(
                MappingInterpretation | NumericInterpretation | BucketInterpretation,
                interpretation,
            ),
            unit_contract=staged,
            expected_unit=sensor.unit,
            staged_source_unit=_staged_source_unit(sensor, staged, staged_source_units),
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
