"""Closed configuration compiler for the core physical-evidence formula."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from typing import Literal, cast

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.house_facts import HouseFact
from .formula_registry import (
    CategoricalFormulaResult,
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
)
from .formula_topology_view import FrozenTopologyView
from .fusion_staging import FormulaStrategy, FusionRule, Stability


@dataclass(frozen=True, slots=True)
class PhysicalEvidenceBinding:
    input_index: int
    role: Literal["primary", "supporting"]
    true_weight: float
    false_weight: float
    required_for_false: bool


@dataclass(frozen=True, slots=True)
class PhysicalEvidenceWeightedConfig:
    bindings: tuple[PhysicalEvidenceBinding, ...]
    true_threshold: float
    false_threshold: float


@dataclass(frozen=True, slots=True)
class ResolvedPhysicalEvidenceBinding:
    binding: PhysicalEvidenceBinding
    admission: Literal["immediate", "corroborating"]
    correlation_group: str


@dataclass(frozen=True, slots=True)
class ResolvedPhysicalEvidencePlan:
    bindings: tuple[ResolvedPhysicalEvidenceBinding, ...]
    true_threshold: float
    false_threshold: float


def _weight(value: object, *, positive: bool) -> float:
    if type(value) not in (int, float):
        raise ValueError("Physical evidence weight or threshold must be numeric")
    try:
        number = float(cast(int | float, value))
    except OverflowError as error:
        raise ValueError("Physical evidence number must be finite") from error
    if not isfinite(number) or (number <= 0 if positive else number < 0):
        raise ValueError("Physical evidence number is outside its positive range")
    return number


def compile_physical_evidence_configuration(
    payload: Mapping[str, object] | None,
) -> PhysicalEvidenceWeightedConfig:
    """Compile exact JSON fields into detached, immutable core values."""
    if not isinstance(payload, Mapping) or set(payload) != {
        "bindings",
        "true_threshold",
        "false_threshold",
    }:
        raise ValueError("Physical evidence configuration has the wrong fields")
    raw_bindings = payload["bindings"]
    if type(raw_bindings) not in (list, tuple) or not raw_bindings:
        raise ValueError("Physical evidence needs nonempty binding entries")
    bindings = []
    seen: set[int] = set()
    for raw in cast(list[object] | tuple[object, ...], raw_bindings):
        if not isinstance(raw, Mapping) or set(raw) != {
            "input_index",
            "role",
            "true_weight",
            "false_weight",
            "required_for_false",
        }:
            raise ValueError("Physical evidence binding has the wrong fields")
        index = raw["input_index"]
        role = raw["role"]
        required = raw["required_for_false"]
        if type(index) is not int or index < 0 or index in seen:
            raise ValueError("Physical evidence binding index must be unique and nonnegative")
        if role not in ("primary", "supporting") or type(role) is not str:
            raise ValueError("Physical evidence binding has an unknown role")
        if type(required) is not bool:
            raise ValueError("Physical evidence false requirement must be boolean")
        true_weight = _weight(raw["true_weight"], positive=True)
        false_weight = _weight(raw["false_weight"], positive=False)
        if required and false_weight <= 0:
            raise ValueError("Required false evidence needs positive false weight")
        seen.add(index)
        bindings.append(
            PhysicalEvidenceBinding(
                index,
                cast(Literal["primary", "supporting"], role),
                true_weight,
                false_weight,
                required,
            )
        )
    true_threshold = _weight(payload["true_threshold"], positive=True)
    false_threshold = _weight(payload["false_threshold"], positive=True)
    true_total = sum(item.true_weight for item in bindings)
    false_total = sum(item.false_weight for item in bindings)
    if not isfinite(true_total) or not isfinite(false_total):
        raise ValueError("Physical evidence configured weight total must be finite")
    if true_threshold > true_total or false_threshold > false_total:
        raise ValueError("Physical evidence threshold exceeds configured weight")
    return PhysicalEvidenceWeightedConfig(tuple(bindings), true_threshold, false_threshold)


def declare_physical_evidence_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    """Declare the fixed boolean output before binding staged Sensor profiles."""
    if type(compiled) is not PhysicalEvidenceWeightedConfig:
        raise TypeError("Physical evidence needs its compiled configuration")
    if (
        type(partial_contracts) is not tuple
        or len(partial_contracts) != len(compiled.bindings)
        or any(type(contract) is not FactValueContract for contract in partial_contracts)
    ):
        raise ValueError("Physical evidence needs exact non-self input contracts")
    if any(contract != FactValueContract("boolean") for contract in partial_contracts):
        raise ValueError("Physical evidence inputs must be boolean")
    return FactValueContract("boolean")


def validate_physical_evidence_binding(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    """Resolve Sensor evidence profiles without querying the candidate registry."""
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or strategy.formula_id != "physical_evidence.weighted_evidence"
        or type(compiled) is not PhysicalEvidenceWeightedConfig
        or type(topology) is not FrozenTopologyView
    ):
        raise TypeError("Physical evidence needs its registered staged Formula binding")
    if (
        type(inputs) is not tuple
        or len(inputs) != len(rule.inputs)
        or len(inputs) != len(compiled.bindings)
        or any(type(item) is not StagedFormulaInput for item in inputs)
    ):
        raise ValueError("Physical evidence needs one staged input per binding")
    if rule.produces != "occupancy.physical" or rule.where.scope not in ("room", "casa"):
        raise ValueError("Physical evidence output must be occupancy.physical at room or casa")
    by_index = {binding.input_index: binding for binding in compiled.bindings}
    if set(by_index) != set(range(len(inputs))):
        raise ValueError("Physical evidence binding indices must cover every input once")
    resolved: list[ResolvedPhysicalEvidenceBinding] = []
    corroborating_weight_by_group: dict[str, float] = {}
    for index, (ref, item) in enumerate(zip(rule.inputs, inputs, strict=True)):
        parts = ref.fact_type.split(".")
        if (
            ref.previous_cycle
            or ref.where != rule.where
            or len(parts) != 4
            or parts[:2] != ["occupancy", "evidence"]
            or not parts[2]
            or parts[3] != item.producer_id
            or item.producer_kind != "sensor"
            or item.contract != FactValueContract("boolean")
            or item.physical_evidence_admission not in ("immediate", "corroborating")
            or item.correlation_group is None
        ):
            raise ValueError("Physical evidence needs same-scope profiled Sensor inputs")
        assert item.physical_evidence_admission is not None
        assert item.correlation_group is not None
        binding = by_index[index]
        resolved.append(
            ResolvedPhysicalEvidenceBinding(
                binding, item.physical_evidence_admission, item.correlation_group
            )
        )
        if item.physical_evidence_admission == "corroborating":
            previous = corroborating_weight_by_group.get(item.correlation_group, 0.0)
            corroborating_weight_by_group[item.correlation_group] = max(
                previous, binding.true_weight
            )
    stability = rule.stability
    no_true_dwell = stability is None or (
        type(stability) is Stability and stability.to_true is None
    )
    if no_true_dwell and any(
        weight >= compiled.true_threshold for weight in corroborating_weight_by_group.values()
    ):
        raise ValueError("One corroborating group cannot meet an instant true threshold")
    plan = ResolvedPhysicalEvidencePlan(
        tuple(resolved), compiled.true_threshold, compiled.false_threshold
    )
    return ResolvedFormulaPlan(plan, FactValueContract("boolean"))


def register_physical_evidence_formula(registry: CoreFormulaRegistry) -> None:
    """Install the closed physical-evidence Formula during core bootstrap."""
    if type(registry) is not CoreFormulaRegistry:
        raise TypeError("Physical evidence needs a core Formula registry")
    registry.register(
        RegisteredFormula(
            "physical_evidence.weighted_evidence",
            "1",
            1,
            "categorical",
            compile_physical_evidence_configuration,
            declare_physical_evidence_output,
            validate_physical_evidence_binding,
            compute_physical_evidence,
        )
    )


def compute_physical_evidence(
    facts: Sequence[HouseFact], configuration: object
) -> CategoricalFormulaResult | None:
    """Reduce correlated observations before directional weighted voting."""
    if type(configuration) is not ResolvedPhysicalEvidencePlan:
        raise TypeError("Physical evidence needs a resolved core plan")
    plan = configuration
    if len(facts) != len(plan.bindings):
        raise ValueError("Physical evidence input count differs from its plan")
    groups: dict[str, list[tuple[bool, float, ResolvedPhysicalEvidenceBinding]]] = {}
    required_false = {
        item.correlation_group for item in plan.bindings if item.binding.required_for_false
    }
    for item in plan.bindings:
        index = item.binding.input_index
        if not 0 <= index < len(facts):
            raise ValueError("Physical evidence binding index is outside input count")
        fact = facts[index]
        if type(fact) is not HouseFact:
            raise TypeError("Physical evidence needs concrete HouseFacts")
        if not fact.how.available:
            continue
        if type(fact.value) is not bool:
            raise ValueError("Available physical evidence must be exact boolean")
        confidence = fact.how.confidence
        if confidence is None:
            raise ValueError("Available physical evidence needs confidence")
        groups.setdefault(item.correlation_group, []).append((fact.value, confidence, item))
    true_score = false_score = total = 0.0
    immediate = False
    represented_false: set[str] = set()
    for group, observations in groups.items():
        directions = {value for value, _, _ in observations}
        if len(directions) != 1:
            continue
        direction = next(iter(directions))
        selected = max(
            observations,
            key=lambda observation: (
                (
                    observation[2].binding.true_weight
                    if direction
                    else observation[2].binding.false_weight
                )
                * observation[1]
            ),
        )
        _, confidence, item = selected
        if direction:
            true_score += item.binding.true_weight * confidence
            total += item.binding.true_weight
            if item.binding.role == "primary" and item.admission == "immediate":
                immediate = True
        else:
            false_score += item.binding.false_weight * confidence
            total += item.binding.false_weight
            represented_false.add(group)
    if immediate or true_score >= plan.true_threshold:
        return CategoricalFormulaResult(True, true_score, total)
    if required_false <= represented_false and false_score >= plan.false_threshold:
        return CategoricalFormulaResult(False, false_score, total)
    return None
