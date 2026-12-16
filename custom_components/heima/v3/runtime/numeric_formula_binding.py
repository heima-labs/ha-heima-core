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
from .staging_error import StagingFailure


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


def _two_inputs(count: int) -> None:
    if count < 2:
        raise StagingFailure("required", "/inputs", "Numeric Formula needs two inputs")
    if count > 2:
        raise StagingFailure(
            "out_of_range", "/inputs", "Numeric Formula has too many inputs", {"max": 2}
        )


def declare_numeric_difference_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    if type(compiled) is not DifferenceConfiguration:
        raise TypeError("Numeric difference needs its compiled configuration")
    _two_inputs(len(partial_contracts))
    for index, contract in enumerate(partial_contracts):
        if contract is None:
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}/previous_cycle",
                "Numeric difference has no self-memory input",
            )
    return FactValueContract("numeric", canonical_unit=compiled.source_unit)


def declare_numeric_hysteresis_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    if type(compiled) is not HysteresisConfiguration:
        raise TypeError("Numeric hysteresis needs its compiled configuration")
    _two_inputs(len(partial_contracts))
    if partial_contracts[0] is None:
        raise StagingFailure(
            "invalid_value", "/inputs/0/previous_cycle", "Numeric hysteresis needs a current input"
        )
    if partial_contracts[1] is not None:
        raise StagingFailure(
            "invalid_value",
            "/inputs/1/previous_cycle",
            "Numeric hysteresis needs previous-cycle self-memory",
        )
    return FactValueContract("boolean")


def validate_numeric_difference(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    if type(compiled) is not DifferenceConfiguration:
        raise TypeError("Numeric difference needs a compiled Fusion binding")
    if any((type(item) is not StagedFormulaInput for item in inputs)):
        raise TypeError("Numeric difference needs staged Formula inputs")
    input_contracts = tuple(item.contract for item in inputs)
    _two_inputs(len(rule.inputs))
    _two_inputs(len(inputs))
    for index, ref in enumerate(rule.inputs):
        if ref.previous_cycle:
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}/previous_cycle",
                "Numeric difference needs current-cycle inputs",
            )
    if rule.where != rule.inputs[0].where:
        raise StagingFailure(
            "invalid_value", "/where", "Numeric difference output must use the minuend Location"
        )
    expected = FactValueContract("numeric", canonical_unit=compiled.source_unit)
    for index, contract in enumerate(input_contracts):
        if contract != expected:
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}/fact_type",
                "Numeric difference input canonical unit must match source_unit",
            )
    return ResolvedFormulaPlan(compiled, expected, destination_rule="first_input")


def validate_numeric_hysteresis(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    if type(compiled) is not HysteresisConfiguration:
        raise TypeError("Numeric hysteresis needs a compiled Fusion binding")
    if any((type(item) is not StagedFormulaInput for item in inputs)):
        raise TypeError("Numeric hysteresis needs staged Formula inputs")
    input_contracts = tuple(item.contract for item in inputs)
    _two_inputs(len(rule.inputs))
    _two_inputs(len(inputs))
    if rule.inputs[0].previous_cycle:
        raise StagingFailure(
            "invalid_value",
            "/inputs/0/previous_cycle",
            "Numeric hysteresis needs a current numeric input",
        )
    if not rule.inputs[1].previous_cycle:
        raise StagingFailure(
            "invalid_value",
            "/inputs/1/previous_cycle",
            "Numeric hysteresis needs previous-cycle self-memory",
        )
    if rule.where != rule.inputs[0].where:
        raise StagingFailure(
            "invalid_value",
            "/where",
            "Numeric hysteresis output must use the numeric input Location",
        )
    if rule.inputs[1].fact_type != rule.produces:
        raise StagingFailure(
            "invalid_value",
            "/inputs/1/fact_type",
            "Numeric hysteresis self-memory must use the output fact type",
        )
    if rule.inputs[1].where != rule.where:
        raise StagingFailure(
            "invalid_value",
            "/inputs/1/where",
            "Numeric hysteresis self-memory must use the output Location",
        )
    source = FactValueContract("numeric", canonical_unit=compiled.source_unit)
    output = FactValueContract("boolean")
    for index, expected in enumerate((source, output)):
        if input_contracts[index] != expected:
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}/fact_type",
                "Numeric hysteresis input contract has wrong kind or source unit",
            )
    if (compiled.direction == "above" and compiled.entry_threshold <= compiled.exit_threshold) or (
        compiled.direction == "below" and compiled.entry_threshold >= compiled.exit_threshold
    ):
        raise StagingFailure(
            "invalid_value",
            "/strategy/configuration/entry_threshold",
            "Numeric hysteresis entry and exit thresholds need strict direction",
        )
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
            configuration_type=DifferenceConfiguration,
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
            configuration_type=HysteresisConfiguration,
        )
    )
