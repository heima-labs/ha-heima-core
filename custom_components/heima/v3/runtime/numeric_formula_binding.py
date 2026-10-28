"""CA4-153 core numeric Formula compilers and claim/unit validators."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from typing import Literal, cast

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.house_facts import HouseFact
from .formula_registry import (
    CoreFormulaRegistry,
    InheritedFormulaResult,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
)
from .formula_topology_view import FrozenTopologyView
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


def declare_numeric_difference_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    if type(compiled) is not DifferenceConfiguration:
        raise TypeError("Numeric difference needs its compiled configuration")
    if type(partial_contracts) is not tuple or len(partial_contracts) != 2:
        raise ValueError("Numeric difference needs two partial input contracts")
    if any(type(contract) is not FactValueContract for contract in partial_contracts):
        raise ValueError("Numeric difference has no self-memory input")
    return FactValueContract("numeric", canonical_unit=compiled.source_unit)


def declare_numeric_hysteresis_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    if type(compiled) is not HysteresisConfiguration:
        raise TypeError("Numeric hysteresis needs its compiled configuration")
    if (
        type(partial_contracts) is not tuple
        or len(partial_contracts) != 2
        or type(partial_contracts[0]) is not FactValueContract
        or partial_contracts[1] is not None
    ):
        raise ValueError("Numeric hysteresis needs numeric input and empty self-memory position")
    return FactValueContract("boolean")


def validate_numeric_difference(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or type(compiled) is not DifferenceConfiguration
    ):
        raise TypeError("Numeric difference needs a compiled Fusion binding")
    if type(topology) is not FrozenTopologyView:
        raise TypeError("Numeric difference needs frozen candidate Topology")
    if type(inputs) is not tuple or any(type(item) is not StagedFormulaInput for item in inputs):
        raise TypeError("Numeric difference needs staged Formula inputs")
    input_contracts = tuple(item.contract for item in inputs)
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
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or type(compiled) is not HysteresisConfiguration
    ):
        raise TypeError("Numeric hysteresis needs a compiled Fusion binding")
    if type(topology) is not FrozenTopologyView:
        raise TypeError("Numeric hysteresis needs frozen candidate Topology")
    if type(inputs) is not tuple or any(type(item) is not StagedFormulaInput for item in inputs):
        raise TypeError("Numeric hysteresis needs staged Formula inputs")
    input_contracts = tuple(item.contract for item in inputs)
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


def _numeric_fact_value(fact: HouseFact) -> float | None:
    if not fact.how.available or type(fact.value) not in (int, float):
        return None
    try:
        value = float(cast(int | float, fact.value))
    except OverflowError:
        return None
    return value if isfinite(value) else None


def compute_numeric_difference(
    facts: Sequence[HouseFact], configuration: object
) -> InheritedFormulaResult | None:
    """Compute minuend minus subtrahend with lower confidence, ties to minuend."""
    if type(configuration) is not DifferenceConfiguration or len(facts) != 2:
        raise TypeError("Numeric difference needs its compiled two-input plan")
    if any(type(fact) is not HouseFact for fact in facts):
        raise TypeError("Numeric difference needs concrete facts")
    first = _numeric_fact_value(facts[0])
    second = _numeric_fact_value(facts[1])
    if first is None or second is None:
        return None
    difference = first - second
    if not isfinite(difference):
        return None
    first_confidence = facts[0].how.confidence
    second_confidence = facts[1].how.confidence
    assert first_confidence is not None and second_confidence is not None
    selected = 0 if first_confidence <= second_confidence else 1
    return InheritedFormulaResult(difference, selected)


def compute_numeric_hysteresis(
    facts: Sequence[HouseFact], configuration: object
) -> InheritedFormulaResult | None:
    """Use valid memory only inside the band and never mask a missing source."""
    if type(configuration) is not HysteresisConfiguration or len(facts) != 2:
        raise TypeError("Numeric hysteresis needs its compiled two-input plan")
    if any(type(fact) is not HouseFact for fact in facts):
        raise TypeError("Numeric hysteresis needs concrete facts")
    current = _numeric_fact_value(facts[0])
    if current is None:
        return None
    config = configuration
    if config.direction == "above":
        if current >= config.entry_threshold:
            return InheritedFormulaResult(True, 0)
        if current <= config.exit_threshold:
            return InheritedFormulaResult(False, 0)
    else:
        if current <= config.entry_threshold:
            return InheritedFormulaResult(True, 0)
        if current >= config.exit_threshold:
            return InheritedFormulaResult(False, 0)
    memory = facts[1]
    if not memory.how.available or type(memory.value) is not bool:
        return None
    current_confidence = facts[0].how.confidence
    memory_confidence = memory.how.confidence
    assert current_confidence is not None and memory_confidence is not None
    selected = 0 if current_confidence <= memory_confidence else 1
    return InheritedFormulaResult(memory.value, selected)


def register_core_numeric_formulas(registry: CoreFormulaRegistry) -> None:
    """Install the two closed numeric formulas during core bootstrap."""
    if type(registry) is not CoreFormulaRegistry:
        raise TypeError("Numeric formulas need a core Formula registry")
    registry.register(
        RegisteredFormula(
            "numeric.difference.v1",
            "1",
            2,
            "inherit_input",
            compile_numeric_difference,
            declare_numeric_difference_output,
            validate_numeric_difference,
            compute_numeric_difference,
        )
    )
    registry.register(
        RegisteredFormula(
            "numeric.hysteresis_condition.v1",
            "1",
            1,
            "inherit_input",
            compile_numeric_hysteresis,
            declare_numeric_hysteresis_output,
            validate_numeric_hysteresis,
            compute_numeric_hysteresis,
        )
    )
