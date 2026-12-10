"""Layer-8 JSON image of the administrator-authored Layer-2 dataclasses."""

from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from re import sub
from types import UnionType
from typing import (
    Any,
    Literal,
    TypeAliasType,
    Union,
    cast,
    get_args,
    get_origin,
    get_type_hints,
)

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location
from ..contracts.payloads import PreparedPayload
from ..contracts.timing import Window
from .actuator_staging import ActuatorDefaults, ActuatorDefinition
from .core_formula_bootstrap import build_initial_core_unit_registry
from .fusion_staging import FactRef, FusionRule, fact_ref_key_bytes
from .mapping_interpretation import (
    NO_DEFAULT,
    MappingInterpretation,
    NoDefault,
    stage_mapping_interpretation,
)
from .numeric_interpretation import (
    Bucket,
    BucketInterpretation,
    NumericInterpretation,
    UnitConversionRef,
    stage_bucket_interpretation,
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
class _MappingInterpretation:
    mapping: dict[str, bool | str]
    default: bool | str | NoDefault


@dataclass(frozen=True)
class _BucketInterpretation:
    buckets: tuple[Bucket, ...]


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


def _pointer(path: str, member: str) -> str:
    return path + "/" + member.replace("~", "~0").replace("/", "~1")


def _kind(cls: type) -> str:
    return sub(r"(?<!^)(?=[A-Z])", "_", cls.__name__.removeprefix("_")).lower()


def _fail(
    code: Literal["required", "invalid_type", "invalid_value", "unsupported"], path: str
) -> StagingFailure:
    return StagingFailure(code, path or None, "Layer-2 definition has an invalid field")


def _decode(value: object, annotation: object, path: str, *, union_member: bool = False) -> object:
    if isinstance(annotation, TypeAliasType):
        return _decode(value, annotation.__value__, path, union_member=union_member)
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in (UnionType, Union):
        if value is None and type(None) in args:
            return None
        non_null = [item for item in args if item is not type(None)]
        if len(non_null) == 1:
            return _decode(value, non_null[0], path)
        members = [item for item in args if isinstance(item, type) and is_dataclass(item)]
        if (len(members) >= 2 or NoDefault in members) and type(value) is dict:
            member_kind = value.get("kind")
            choices = {_kind(item): item for item in members}
            if member_kind is not None and type(member_kind) is not str:
                raise _fail("invalid_type", _pointer(path, "kind"))
            if member_kind not in choices:
                raise _fail(
                    "required" if member_kind is None else "invalid_value",
                    _pointer(path, "kind"),
                )
            return _decode(value, choices[member_kind], path, union_member=True)
        if len(members) >= 2 and type(value) is not dict:
            raise _fail("invalid_type", path)
        for item in args:
            if item is type(None):
                continue
            try:
                return _decode(value, item, path)
            except StagingFailure:
                continue
        raise _fail("invalid_type", path)
    if annotation is Any or annotation is object:
        try:
            canonical_json_bytes(value)
        except (TypeError, ValueError) as error:
            raise _fail("invalid_value", path) from error
        return value
    if origin is Literal:
        if value not in args or type(value) is not type(
            next(item for item in args if item == value)
        ):
            raise _fail("invalid_value", path)
        return value
    if origin is tuple:
        if type(value) is not list:
            raise _fail("invalid_type", path)
        item_type = args[0]
        if len(args) > 1 and args[1] is not Ellipsis:
            if len(value) != len(args):
                raise _fail("invalid_value", path)
            return tuple(
                _decode(item, args[index], _pointer(path, str(index)))
                for index, item in enumerate(value)
            )
        return tuple(
            _decode(item, item_type, _pointer(path, str(index))) for index, item in enumerate(value)
        )
    if origin is frozenset:
        if type(value) is not list:
            raise _fail("invalid_type", path)
        result = frozenset(
            _decode(item, args[0], _pointer(path, str(index))) for index, item in enumerate(value)
        )
        if len(result) != len(value):
            raise _fail("invalid_value", path)
        return result
    if origin in (dict, Mapping):
        if args[0] is str:
            if type(value) is not dict or any(type(key) is not str for key in value):
                raise _fail("invalid_type", path)
            return {key: _decode(item, args[1], _pointer(path, key)) for key, item in value.items()}
        if type(value) is not list:
            raise _fail("invalid_type", path)
        decoded_map: dict[object, object] = {}
        previous_key_bytes: bytes | None = None
        for index, row in enumerate(value):
            item_path = _pointer(path, str(index))
            if type(row) is not dict or set(row) != {"key", "value"}:
                raise _fail("invalid_value", item_path)
            key = _decode(row["key"], args[0], _pointer(item_path, "key"))
            key_bytes = fact_ref_key_bytes(cast(FactRef, key))
            if previous_key_bytes is not None and key_bytes <= previous_key_bytes:
                raise _fail("invalid_value", _pointer(item_path, "key"))
            previous_key_bytes = key_bytes
            decoded_map[key] = _decode(row["value"], args[1], _pointer(item_path, "value"))
        return decoded_map
    if annotation in (str, bool, int, float):
        if annotation is float:
            if type(value) not in (int, float):
                raise _fail("invalid_type", path)
            return float(cast(int | float, value))
        if type(value) is not annotation:
            raise _fail("invalid_type", path)
        return value
    if isinstance(annotation, type) and is_dataclass(annotation):
        if type(value) is not dict:
            raise _fail("invalid_type", path)
        row = cast(dict[str, object], value)
        if any(type(key) is not str for key in row):
            raise _fail("invalid_type", path)
        expected = {field.name for field in fields(annotation)}
        actual = set(row) - ({"kind"} if union_member else set())
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        if missing:
            raise _fail("required", _pointer(path, missing[0]))
        if extra:
            raise _fail("invalid_value", _pointer(path, extra[0]))
        hints = get_type_hints(annotation)
        decoded = {name: _decode(row[name], hints[name], _pointer(path, name)) for name in expected}
        try:
            if annotation is NoDefault:
                return NO_DEFAULT
            if annotation is _MappingInterpretation:
                default = decoded["default"]
                if type(default) is NoDefault:
                    default = NO_DEFAULT
                return stage_mapping_interpretation(
                    cast(dict[str, bool | str], decoded["mapping"]),
                    default=cast(bool | str | NoDefault, default),
                )
            if annotation is _BucketInterpretation:
                return stage_bucket_interpretation(cast(tuple[Bucket, ...], decoded["buckets"]))
            return annotation(**decoded)
        except (TypeError, ValueError) as error:
            if isinstance(error, StagingFailure):
                raise error.prefix(path) from error
            if annotation is Window:
                raise StagingFailure(
                    "out_of_range", _pointer(path, "seconds"), str(error), {"min": 0}
                ) from error
            raise StagingFailure("invalid_value", path or None, str(error)) from error
    raise _fail("unsupported", path)


def _encode(value: object, *, tagged: bool = False) -> object:
    if value is None or type(value) in (str, bool, int, float):
        return value
    if type(value) is NoDefault:
        return {"kind": "no_default"}
    if isinstance(value, Mapping):
        if all(type(key) is str for key in value):
            return {key: _encode(item) for key, item in value.items()}
        return [
            {"key": _encode(key), "value": _encode(item)}
            for key, item in sorted(
                value.items(), key=lambda pair: fact_ref_key_bytes(cast(FactRef, pair[0]))
            )
        ]
    if isinstance(value, (tuple, list)):
        return [_encode(item) for item in value]
    if isinstance(value, frozenset):
        return [_encode(item) for item in sorted(value)]
    if is_dataclass(value):
        hints = get_type_hints(type(value))
        result = {
            field.name: _encode(
                getattr(value, field.name), tagged=_union_has_dataclass_members(hints[field.name])
            )
            for field in fields(value)
        }
        if tagged:
            result["kind"] = _kind(type(value))
        return result
    raise TypeError("Unsupported Layer-2 definition value")


def _union_has_dataclass_members(annotation: object) -> bool:
    if isinstance(annotation, TypeAliasType):
        annotation = annotation.__value__
    if get_origin(annotation) not in (UnionType, Union):
        return False
    return sum(isinstance(item, type) and is_dataclass(item) for item in get_args(annotation)) >= 2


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
    return cast(dict[str, object], _encode(source))


def decode_layer2_definition(kind: str, value: object) -> object:
    """Validate every declared field and stage the internal Sensor representation."""
    if kind not in _KINDS:
        raise _fail("unsupported", "/object_kind")
    spec = _decode(value, _KINDS[kind], "")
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
