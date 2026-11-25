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
from .staging_error import StagingFailure

# Staging failures carry Fusion payload pointers; the configuration lives at `/configuration`.
_CONFIGURATION = "/configuration"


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
    vacancy: Literal["required", "sufficient"] = "required"


@dataclass(frozen=True, slots=True)
class ResolvedPhysicalEvidencePlan:
    bindings: tuple[ResolvedPhysicalEvidenceBinding, ...]
    true_threshold: float
    false_threshold: float
    self_input_index: int | None = None


def _weight(value: object, path: str, *, positive: bool) -> float:
    if type(value) not in (int, float):
        raise StagingFailure(
            "invalid_type",
            path,
            "Physical evidence weight or threshold must be numeric",
        )
    try:
        number = float(cast(int | float, value))
    except OverflowError as error:
        raise StagingFailure(
            "out_of_range", path, "Physical evidence number must be finite"
        ) from error
    if not isfinite(number) or (number <= 0 if positive else number < 0):
        raise StagingFailure(
            "out_of_range",
            path,
            "Physical evidence number is outside its positive range",
            {"min": 0},
        )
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
        raise StagingFailure(
            "required",
            _CONFIGURATION,
            "Physical evidence configuration has the wrong fields",
        )
    raw_bindings = payload["bindings"]
    if type(raw_bindings) not in (list, tuple) or not raw_bindings:
        raise StagingFailure(
            "required",
            f"{_CONFIGURATION}/bindings",
            "Physical evidence needs nonempty binding entries",
        )
    bindings = []
    seen: set[int] = set()
    for position, raw in enumerate(cast(list[object] | tuple[object, ...], raw_bindings)):
        path = f"{_CONFIGURATION}/bindings/{position}"
        if not isinstance(raw, Mapping) or set(raw) != {
            "input_index",
            "role",
            "true_weight",
            "false_weight",
            "required_for_false",
        }:
            raise StagingFailure("required", path, "Physical evidence binding has the wrong fields")
        index = raw["input_index"]
        role = raw["role"]
        required = raw["required_for_false"]
        if type(index) is not int:
            raise StagingFailure(
                "invalid_type",
                f"{path}/input_index",
                "Physical evidence binding index is no integer",
            )
        if index < 0:
            raise StagingFailure(
                "out_of_range",
                f"{path}/input_index",
                "Physical evidence binding index must be nonnegative",
                {"min": 0},
            )
        if index in seen:
            raise StagingFailure(
                "duplicate",
                f"{path}/input_index",
                "Physical evidence binding index must be unique",
            )
        if type(role) is not str or role not in ("primary", "supporting"):
            raise StagingFailure(
                "invalid_value",
                f"{path}/role",
                "Physical evidence binding has an unknown role",
            )
        if type(required) is not bool:
            raise StagingFailure(
                "invalid_type",
                f"{path}/required_for_false",
                "Physical evidence false requirement must be boolean",
            )
        true_weight = _weight(raw["true_weight"], f"{path}/true_weight", positive=True)
        false_weight = _weight(raw["false_weight"], f"{path}/false_weight", positive=False)
        if required and false_weight <= 0:
            raise StagingFailure(
                "out_of_range",
                f"{path}/false_weight",
                "Required false evidence needs positive false weight",
                {"min": 0},
            )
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
    true_threshold = _weight(
        payload["true_threshold"], f"{_CONFIGURATION}/true_threshold", positive=True
    )
    false_threshold = _weight(
        payload["false_threshold"], f"{_CONFIGURATION}/false_threshold", positive=True
    )
    true_total = sum(item.true_weight for item in bindings)
    false_total = sum(item.false_weight for item in bindings)
    if not isfinite(true_total) or not isfinite(false_total):
        raise StagingFailure(
            "out_of_range",
            f"{_CONFIGURATION}/bindings",
            "Physical evidence configured weight total must be finite",
        )
    if true_threshold > true_total:
        raise StagingFailure(
            "out_of_range",
            f"{_CONFIGURATION}/true_threshold",
            "Physical evidence threshold exceeds configured weight",
            {"max": true_total},
        )
    if false_threshold > false_total:
        raise StagingFailure(
            "out_of_range",
            f"{_CONFIGURATION}/false_threshold",
            "Physical evidence threshold exceeds configured weight",
            {"max": false_total},
        )
    return PhysicalEvidenceWeightedConfig(tuple(bindings), true_threshold, false_threshold)


def declare_physical_evidence_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    """Declare the fixed boolean output before binding staged Sensor profiles."""
    if type(compiled) is not PhysicalEvidenceWeightedConfig:
        raise StagingFailure(
            "invalid_type",
            _CONFIGURATION,
            "Physical evidence needs its compiled configuration",
        )
    if not compiled.bindings or len(partial_contracts) not in (
        len(compiled.bindings),
        len(compiled.bindings) + 1,
    ):
        raise StagingFailure(
            "conflict",
            f"{_CONFIGURATION}/bindings",
            "Physical evidence needs one binding per input",
        )
    for index, contract in enumerate(partial_contracts[: len(compiled.bindings)]):
        if type(contract) is not FactValueContract:
            raise StagingFailure(
                "unsupported",
                f"/inputs/{index}",
                "Physical evidence needs non-self input contracts",
            )
        if contract != FactValueContract("boolean"):
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}/fact_type",
                "Physical evidence inputs must be boolean",
            )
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
        strategy.formula_id != "physical_evidence.weighted_evidence"
        or type(compiled) is not PhysicalEvidenceWeightedConfig
    ):
        raise StagingFailure(
            "unknown_reference",
            _CONFIGURATION,
            "Physical evidence needs its registered staged Formula binding",
        )
    if len(inputs) != len(rule.inputs) or any(
        type(item) is not StagedFormulaInput for item in inputs
    ):
        raise StagingFailure(
            "conflict",
            f"{_CONFIGURATION}/bindings",
            "Physical evidence needs one staged input per binding",
        )
    if rule.produces != "occupancy.physical":
        raise StagingFailure(
            "invalid_value",
            "/produces",
            "Physical evidence output must be occupancy.physical",
        )
    if rule.where.scope not in ("room", "casa"):
        raise StagingFailure(
            "invalid_value",
            "/where",
            "Physical evidence output must be at room or casa",
        )
    if rule.where.scope == "casa" and rule.fusion_id != "casa_occupancy":
        raise StagingFailure("conflict", "/where", "Casa aggregate is core-derived")
    if rule.where.scope == "room" and not rule.fusion_id.startswith("room_occupancy."):
        raise StagingFailure("conflict", "/where", "Room aggregate is core-derived")
    self_index: int | None = None
    if rule.where.scope == "room":
        self_index = len(inputs) - 1
        if (
            len(inputs) != len(compiled.bindings) + 1
            or not rule.inputs[self_index].previous_cycle
            or rule.inputs[self_index].fact_type != rule.produces
            or rule.inputs[self_index].where != rule.where
            or inputs[self_index].contract != FactValueContract("boolean")
        ):
            raise StagingFailure(
                "conflict", "/inputs", "Room physical evidence needs last self input"
            )
    elif len(inputs) != len(compiled.bindings) or any(ref.previous_cycle for ref in rule.inputs):
        raise StagingFailure("conflict", "/inputs", "Casa physical evidence forbids self input")
    by_index = {binding.input_index: binding for binding in compiled.bindings}
    for position, binding in enumerate(compiled.bindings):
        if binding.input_index >= len(compiled.bindings):
            raise StagingFailure(
                "out_of_range",
                f"{_CONFIGURATION}/bindings/{position}/input_index",
                "Physical evidence binding index is outside input count",
                {"min": 0, "max": len(compiled.bindings) - 1},
            )
    if set(by_index) != set(range(len(compiled.bindings))):
        raise StagingFailure(
            "conflict", f"{_CONFIGURATION}/bindings", "Bindings must cover every evidence input"
        )
    resolved: list[ResolvedPhysicalEvidenceBinding] = []
    corroborating_weight_by_group: dict[str, float] = {}
    profiles: dict[str, tuple[str, str, str, float, float, bool]] = {}
    for index, (ref, item) in enumerate(
        zip(rule.inputs[: len(compiled.bindings)], inputs, strict=False)
    ):
        parts = ref.fact_type.split(".")
        room_aggregate = (
            rule.where.scope == "casa"
            and ref.fact_type == "occupancy.physical"
            and ref.where.scope == "room"
            and item.producer_kind in ("sensor", "fusion")
        )
        admission = "immediate" if room_aggregate else item.physical_evidence_admission
        vacancy = (
            "required"
            if room_aggregate or parts[2:3] == ["person"]
            else item.physical_evidence_vacancy
        )
        group = f"room:{ref.where.room_id}" if room_aggregate else item.correlation_group
        if (
            ref.previous_cycle
            or not (
                room_aggregate
                or (
                    ref.where == rule.where
                    and len(parts) == 4
                    and parts[:2] == ["occupancy", "evidence"]
                    and bool(parts[2])
                    and parts[3] == item.producer_id
                    and item.producer_kind == "sensor"
                )
            )
            or item.contract != FactValueContract("boolean")
            or admission not in ("immediate", "corroborating")
            or vacancy not in ("required", "sufficient")
            or group is None
        ):
            raise StagingFailure(
                "invalid_value",
                f"/inputs/{index}",
                "Physical evidence needs profiled evidence or a generated Room input",
            )
        assert admission is not None and group is not None
        binding = by_index[index]
        if vacancy == "sufficient" and binding.false_weight <= 0:
            raise StagingFailure(
                "out_of_range",
                f"{_CONFIGURATION}/bindings/{index}/false_weight",
                "Sufficient vacancy needs positive false weight",
                {"min": 0},
            )
        profile = (
            binding.role,
            admission,
            vacancy,
            binding.true_weight,
            binding.false_weight,
            binding.required_for_false,
        )
        if group in profiles and profiles[group] != profile:
            raise StagingFailure(
                "conflict",
                f"{_CONFIGURATION}/bindings/{index}",
                "One physical evidence group needs one profile",
            )
        profiles[group] = profile
        resolved.append(ResolvedPhysicalEvidenceBinding(binding, admission, group, vacancy))
        if admission == "corroborating":
            previous = corroborating_weight_by_group.get(group, 0.0)
            corroborating_weight_by_group[group] = max(previous, binding.true_weight)
    stability = rule.stability
    no_true_dwell = stability is None or (
        type(stability) is Stability and stability.to_true is None
    )
    if no_true_dwell and any(
        weight >= compiled.true_threshold for weight in corroborating_weight_by_group.values()
    ):
        raise StagingFailure(
            "conflict",
            f"{_CONFIGURATION}/true_threshold",
            "One corroborating group cannot meet an instant true threshold",
        )
    plan = ResolvedPhysicalEvidencePlan(
        tuple(resolved), compiled.true_threshold, compiled.false_threshold, self_index
    )
    return ResolvedFormulaPlan(
        plan,
        FactValueContract("boolean"),
        frozenset({self_index}) if self_index is not None else frozenset(),
    )


def register_physical_evidence_formula(registry: CoreFormulaRegistry) -> None:
    """Install the closed physical-evidence Formula during core bootstrap."""
    registry.register(
        RegisteredFormula(
            "physical_evidence.weighted_evidence",
            "2",
            1,
            "categorical",
            compile_physical_evidence_configuration,
            declare_physical_evidence_output,
            validate_physical_evidence_binding,
            compute_physical_evidence,
            configuration_type=PhysicalEvidenceWeightedConfig,
        )
    )


def compute_physical_evidence(
    facts: Sequence[HouseFact], configuration: object
) -> CategoricalFormulaResult | None:
    """Reduce correlated observations before directional weighted voting."""
    if type(configuration) is not ResolvedPhysicalEvidencePlan:
        raise TypeError("Physical evidence needs a resolved core plan")
    plan = configuration
    if len(facts) != len(plan.bindings) + (plan.self_input_index is not None):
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
    retained_true = False
    sufficient_false = False
    conflicted = False
    for group, observations in groups.items():
        directions = {value for value, _, _ in observations}
        if len(directions) != 1:
            conflicted = True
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
            retained_true = True
            true_score += item.binding.true_weight * confidence
            total += item.binding.true_weight
            if item.binding.role == "primary" and item.admission == "immediate":
                immediate = True
        else:
            false_score += item.binding.false_weight * confidence
            total += item.binding.false_weight
            represented_false.add(group)
            if item.vacancy == "sufficient":
                sufficient_false = True
    if immediate or true_score >= plan.true_threshold:
        return CategoricalFormulaResult(True, true_score, total)
    if (
        not retained_true
        and not conflicted
        and (
            sufficient_false
            or (required_false <= represented_false and false_score >= plan.false_threshold)
        )
    ):
        return CategoricalFormulaResult(False, false_score, total)
    if plan.self_input_index is not None and not conflicted and total > 0:
        previous = facts[plan.self_input_index]
        if previous.how.available:
            support = true_score if previous.value else false_score
            return CategoricalFormulaResult(cast(bool, previous.value), support, total, True)
    return None
