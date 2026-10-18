"""Strict Layer-2 numeric input, explicit unit conversion and total buckets."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import freeze_house_fact_value

_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
type NumericDiagnostic = Literal["invalid_numeric_input", "invalid_converted_number"]


def _identifier(value: str, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


def parse_strict_number(raw: object) -> float | None:
    """Return a finite float, or None for any invalid HA numeric input."""
    if type(raw) is str:
        if _DECIMAL.fullmatch(raw) is None:
            return None
    elif type(raw) not in (int, float):
        return None
    try:
        value = float(cast(str | int | float, raw))
    except ValueError, OverflowError:
        return None
    return value if isfinite(value) else None


@dataclass(frozen=True, slots=True)
class UnitConversionRef:
    conversion_id: str
    version: str

    def __post_init__(self) -> None:
        _identifier(self.conversion_id, "Conversion id")
        _identifier(self.version, "Conversion version")


@dataclass(frozen=True, slots=True)
class RegisteredUnitConversion:
    ref: UnitConversionRef
    source_unit: str
    canonical_unit: str
    convert: Callable[[float], float]

    def __post_init__(self) -> None:
        if type(self.ref) is not UnitConversionRef:
            raise TypeError("Registered conversion needs a concrete reference")
        self.ref.__post_init__()
        _identifier(self.source_unit, "Source unit")
        _identifier(self.canonical_unit, "Canonical unit")
        if self.source_unit == self.canonical_unit:
            raise ValueError("Identity conversion must not be registered")
        if not callable(self.convert):
            raise TypeError("Registered conversion needs a pure callable")


@dataclass(frozen=True, slots=True, init=False)
class CoreUnitConversionRegistry:
    """Frozen core registrations; this is never administrator configuration."""

    units: frozenset[str]
    conversions: Mapping[UnitConversionRef, RegisteredUnitConversion]

    def __init__(self) -> None:
        raise TypeError("Build core unit conversions before staging")


def build_core_unit_conversion_registry(
    units: frozenset[str], conversions: tuple[RegisteredUnitConversion, ...]
) -> CoreUnitConversionRegistry:
    if type(units) is not frozenset or type(conversions) is not tuple:
        raise TypeError("Core unit inventory must be immutable")
    for unit in units:
        _identifier(unit, "Core unit")
    entries: dict[UnitConversionRef, RegisteredUnitConversion] = {}
    for conversion in conversions:
        if type(conversion) is not RegisteredUnitConversion:
            raise TypeError("Core conversion must be a concrete registration")
        conversion.__post_init__()
        if conversion.source_unit not in units or conversion.canonical_unit not in units:
            raise ValueError("Conversion uses an unknown core unit")
        if conversion.ref in entries:
            raise ValueError("Duplicate core conversion reference")
        entries[conversion.ref] = conversion
    registry = object.__new__(CoreUnitConversionRegistry)
    object.__setattr__(registry, "units", units)
    object.__setattr__(registry, "conversions", MappingProxyType(entries))
    return registry


@dataclass(frozen=True, slots=True, init=False)
class StagedQuantitativeUnitContract:
    source_unit: str
    canonical_unit: str
    source_unit_authority: Literal["ha_state_metadata", "declared_attribute_contract"]
    conversion_ref: UnitConversionRef | None
    _convert: Callable[[float], float] | None

    def __init__(self) -> None:
        raise TypeError("Stage a quantitative unit contract")

    def normalize(self, raw: object) -> tuple[float | None, NumericDiagnostic | None]:
        value = parse_strict_number(raw)
        if value is None:
            return None, "invalid_numeric_input"
        converter = self._convert
        try:
            converted = value if converter is None else converter(value)
        except ArithmeticError, ValueError, TypeError:
            return None, "invalid_converted_number"
        if type(converted) not in (int, float):
            return None, "invalid_converted_number"
        try:
            result = float(converted)
        except OverflowError:
            return None, "invalid_converted_number"
        if not isfinite(result):
            return None, "invalid_converted_number"
        return result, None


def stage_quantitative_unit_contract(
    *,
    source_unit: str,
    canonical_unit: str,
    source_unit_authority: Literal["ha_state_metadata", "declared_attribute_contract"],
    conversion_ref: UnitConversionRef | None,
    registry: CoreUnitConversionRegistry,
) -> StagedQuantitativeUnitContract:
    if type(registry) is not CoreUnitConversionRegistry:
        raise TypeError("Unit contract needs the frozen core registry")
    if source_unit not in registry.units or canonical_unit not in registry.units:
        raise ValueError("Unit contract uses an unknown core unit")
    if source_unit_authority not in ("ha_state_metadata", "declared_attribute_contract"):
        raise ValueError("Unknown source unit authority")
    if source_unit == canonical_unit:
        if conversion_ref is not None:
            raise ValueError("Identity unit contract must not select a conversion")
        converter = None
    else:
        if type(conversion_ref) is not UnitConversionRef:
            raise ValueError("Differing units require a registered conversion")
        registered = registry.conversions.get(conversion_ref)
        if registered is None or (
            registered.source_unit,
            registered.canonical_unit,
        ) != (source_unit, canonical_unit):
            raise ValueError("Unit conversion does not match the exact unit pair")
        converter = registered.convert
    result = object.__new__(StagedQuantitativeUnitContract)
    object.__setattr__(result, "source_unit", source_unit)
    object.__setattr__(result, "canonical_unit", canonical_unit)
    object.__setattr__(result, "source_unit_authority", source_unit_authority)
    object.__setattr__(result, "conversion_ref", conversion_ref)
    object.__setattr__(result, "_convert", converter)
    return result


@dataclass(frozen=True, slots=True)
class NumericReadResult:
    available: bool
    value: float | None
    diagnostic: NumericDiagnostic | None


@dataclass(frozen=True, slots=True)
class NumericInterpretation:
    def decode(self, raw: object, unit: StagedQuantitativeUnitContract) -> NumericReadResult:
        if type(unit) is not StagedQuantitativeUnitContract:
            raise TypeError("Numeric interpretation needs a staged unit contract")
        value, diagnostic = unit.normalize(raw)
        return NumericReadResult(value is not None, value, diagnostic)


@dataclass(frozen=True, slots=True)
class Bucket:
    label: str
    upper_bound: float | None

    def __post_init__(self) -> None:
        if type(self.label) is not str:
            raise TypeError("Bucket label must be a primitive string")
        freeze_house_fact_value(self.label)
        bound = self.upper_bound
        if bound is not None and (type(bound) not in (int, float) or not isfinite(bound)):
            raise ValueError("Bucket upper bound must be finite numeric or open-ended")


@dataclass(frozen=True, slots=True)
class BucketReadResult:
    available: bool
    value: str | None
    diagnostic: NumericDiagnostic | None


@dataclass(frozen=True, slots=True, init=False)
class BucketInterpretation:
    buckets: tuple[Bucket, ...]

    def __init__(self) -> None:
        raise TypeError("Stage ordered buckets before evaluation")

    def decode(self, raw: object, unit: StagedQuantitativeUnitContract) -> BucketReadResult:
        if type(unit) is not StagedQuantitativeUnitContract:
            raise TypeError("Bucket interpretation needs a staged unit contract")
        value, diagnostic = unit.normalize(raw)
        if value is None:
            return BucketReadResult(False, None, diagnostic)
        for bucket in self.buckets:
            if bucket.upper_bound is None or value <= bucket.upper_bound:
                return BucketReadResult(True, bucket.label, None)
        raise RuntimeError("Staged buckets have no open-ended top")


def stage_bucket_interpretation(buckets: tuple[Bucket, ...]) -> BucketInterpretation:
    if type(buckets) is not tuple or not buckets:
        raise ValueError("Bucket interpretation requires a nonempty tuple")
    previous: float | None = None
    for index, bucket in enumerate(buckets):
        if type(bucket) is not Bucket:
            raise TypeError("Bucket interpretation requires concrete buckets")
        bucket.__post_init__()
        bound = bucket.upper_bound
        if bound is None:
            if index != len(buckets) - 1:
                raise ValueError("Open-ended bucket must be last")
        elif previous is not None and bound <= previous:
            raise ValueError("Bucket upper bounds must strictly increase")
        else:
            previous = bound
    if buckets[-1].upper_bound is not None:
        raise ValueError("Bucket interpretation requires an open-ended top")
    result = object.__new__(BucketInterpretation)
    object.__setattr__(result, "buckets", buckets)
    return result
