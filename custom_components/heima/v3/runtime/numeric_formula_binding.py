"""CA4-153 core numeric Formula compilers and claim/unit validators."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from typing import Literal, cast

from ..contracts.fact_value_contract import FactValueContract
from .formula_registry import ResolvedFormulaPlan
from .fusion_staging import FormulaStrategy, FusionRule


@dataclass(frozen=True, slots=True)
class DifferenceConfiguration:
    source_unit: str


@dataclass(frozen=True, slots=True)
class HysteresisConfiguration:
    source_unit: str
    direction: Literal["above", "below"]
    entry_threshold: float
    exit_threshold: float


def _source_unit(value: object) -> str:
    if type(value) is not str or not value:
        raise ValueError("Numeric Formula needs a nonempty source unit")
    FactValueContract("numeric", canonical_unit=value)
    return value


def _finite_threshold(value: object) -> float:
    if type(value) not in (int, float):
        raise ValueError("Hysteresis threshold must be finite non-boolean numeric")
    try:
        number = float(cast(int | float, value))
    except OverflowError as error:
        raise ValueError("Hysteresis threshold must be finite") from error
    if not isfinite(number):
        raise ValueError("Hysteresis threshold must be finite")
    return number


def compile_numeric_difference(payload: Mapping[str, object] | None) -> DifferenceConfiguration:
    if not isinstance(payload, Mapping) or set(payload) != {"source_unit"}:
        raise ValueError("Numeric difference needs exactly source_unit")
    return DifferenceConfiguration(_source_unit(payload["source_unit"]))


def compile_numeric_hysteresis(payload: Mapping[str, object] | None) -> HysteresisConfiguration:
    if not isinstance(payload, Mapping) or set(payload) != {
        "source_unit",
        "direction",
        "entry_threshold",
        "exit_threshold",
    }:
        raise ValueError("Numeric hysteresis has the wrong configuration fields")
    direction = payload["direction"]
    if type(direction) is not str or direction not in ("above", "below"):
        raise ValueError("Numeric hysteresis direction must be above or below")
    return HysteresisConfiguration(
        _source_unit(payload["source_unit"]),
        cast(Literal["above", "below"], direction),
        _finite_threshold(payload["entry_threshold"]),
        _finite_threshold(payload["exit_threshold"]),
    )


def _ordered_contracts(input_contracts: tuple[FactValueContract, ...], count: int) -> None:
    if (
        type(input_contracts) is not tuple
        or len(input_contracts) != count
        or any(type(contract) is not FactValueContract for contract in input_contracts)
    ):
        raise ValueError("Numeric Formula needs exact ordered input contracts")
    for contract in input_contracts:
        contract.__post_init__()


def validate_numeric_difference(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    input_contracts: tuple[FactValueContract, ...],
) -> ResolvedFormulaPlan:
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or type(compiled) is not DifferenceConfiguration
    ):
        raise TypeError("Numeric difference needs a compiled Fusion binding")
    _ordered_contracts(input_contracts, 2)
    if len(rule.inputs) != 2 or any(ref.previous_cycle for ref in rule.inputs):
        raise ValueError("Numeric difference needs two current-cycle inputs")
    if rule.where != rule.inputs[0].where:
        raise ValueError("Numeric difference output must use the minuend Location")
    expected = FactValueContract("numeric", canonical_unit=compiled.source_unit)
    if input_contracts != (expected, expected):
        raise ValueError("Numeric difference input canonical units must match source_unit")
    return ResolvedFormulaPlan(compiled, expected, destination_rule="first_input")


def validate_numeric_hysteresis(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    input_contracts: tuple[FactValueContract, ...],
) -> ResolvedFormulaPlan:
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or type(compiled) is not HysteresisConfiguration
    ):
        raise TypeError("Numeric hysteresis needs a compiled Fusion binding")
    _ordered_contracts(input_contracts, 2)
    if len(rule.inputs) != 2 or rule.inputs[0].previous_cycle or not rule.inputs[1].previous_cycle:
        raise ValueError("Numeric hysteresis needs current numeric then previous boolean")
    if rule.where != rule.inputs[0].where or (rule.inputs[1].fact_type, rule.inputs[1].where) != (
        rule.produces,
        rule.where,
    ):
        raise ValueError("Numeric hysteresis needs an exact self-memory output Location")
    source = FactValueContract("numeric", canonical_unit=compiled.source_unit)
    output = FactValueContract("boolean")
    if input_contracts != (source, output):
        raise ValueError("Numeric hysteresis input contracts have wrong kind or source unit")
    if (compiled.direction == "above" and compiled.entry_threshold <= compiled.exit_threshold) or (
        compiled.direction == "below" and compiled.entry_threshold >= compiled.exit_threshold
    ):
        raise ValueError("Numeric hysteresis entry and exit thresholds need strict direction")
    return ResolvedFormulaPlan(compiled, output, frozenset({1}), "first_input")
