"""Core-owned, frozen Formula registry and bounded configuration boundary."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, is_dataclass
from math import isfinite
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.confidence import categorical_confidence, continuous_confidence
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.house_facts import HouseFact
from ..contracts.payloads import freeze_house_fact_value
from .staging_error import StagingFailure

if TYPE_CHECKING:
    from .formula_topology_view import FrozenTopologyView
    from .fusion_staging import FormulaStrategy, FusionRule

type FormulaConfidenceMode = Literal["continuous", "categorical", "inherit_input"]


@dataclass(frozen=True, slots=True)
class ContinuousFormulaResult:
    value: float
    dispersion: float


@dataclass(frozen=True, slots=True)
class CategoricalFormulaResult:
    value: object
    support: float
    total: float
    continued: bool = False


@dataclass(frozen=True, slots=True)
class InheritedFormulaResult:
    value: object
    confidence_input_index: int


type FormulaResult = ContinuousFormulaResult | CategoricalFormulaResult | InheritedFormulaResult


def _value_matches_contract(value: object, contract: FactValueContract) -> bool:
    if contract.kind == "boolean":
        return type(value) is bool
    if contract.kind == "categorical":
        return type(value) is str and value in (contract.vocabulary or ())
    if contract.kind == "numeric":
        return type(value) in (int, float) and isfinite(float(cast(int | float, value)))
    return False


@dataclass(frozen=True, slots=True)
class FormulaEvaluation:
    value: object = None
    confidence: float | None = None
    contract_violation: bool = False
    continued: bool = False

    @property
    def available(self) -> bool:
        return self.confidence is not None


@dataclass(frozen=True, slots=True)
class ResolvedFormulaPlan:
    """CA4-153 final compiled configuration and declared output claim contract."""

    configuration: object
    output_contract: FactValueContract
    permitted_previous_positions: frozenset[int] = frozenset()
    destination_rule: Literal["join", "first_input"] = "join"

    def __post_init__(self) -> None:
        self.output_contract.__post_init__()
        if any(type(index) is not int or index < 0 for index in self.permitted_previous_positions):
            raise ValueError("Formula self-memory positions must be nonnegative integers")
        if self.destination_rule not in ("join", "first_input"):
            raise ValueError("Unknown core Formula destination rule")


@dataclass(frozen=True, slots=True)
class StagedFormulaInput:
    """Exact ordered staged producer metadata available to a core validator."""

    contract: FactValueContract
    producer_kind: Literal["sensor", "fusion", "core", "extension"]
    producer_id: str
    physical_evidence_admission: Literal["immediate", "corroborating"] | None = None
    correlation_group: str | None = None
    physical_evidence_vacancy: Literal["required", "sufficient"] | None = None

    def __post_init__(self) -> None:
        self.contract.__post_init__()
        if self.producer_kind not in ("sensor", "fusion", "core", "extension"):
            raise ValueError("Formula input has an unknown producer kind")
        if not self.producer_id:
            raise ValueError("Formula input needs a staged producer id")
        canonical_json_bytes(self.producer_id)
        if self.physical_evidence_admission is None:
            if self.correlation_group is not None or self.physical_evidence_vacancy is not None:
                raise ValueError("Formula evidence group needs Sensor admission")
        else:
            if self.physical_evidence_vacancy is None:
                object.__setattr__(self, "physical_evidence_vacancy", "required")
            if (
                self.producer_kind != "sensor"
                or self.physical_evidence_admission not in ("immediate", "corroborating")
                or type(self.correlation_group) is not str
                or not self.correlation_group
                or self.physical_evidence_vacancy not in ("required", "sufficient")
            ):
                raise ValueError("Formula evidence profile needs a staged Sensor")


@dataclass(frozen=True, slots=True)
class RegisteredFormula:
    formula_id: str
    implementation_version: str
    min_inputs: int
    confidence_mode: FormulaConfidenceMode
    compile_configuration: Callable[[Mapping[str, object] | None], object]
    declare_output_contract: Callable[
        [object, tuple[FactValueContract | None, ...]], FactValueContract
    ]
    validate_binding: Callable[
        [FusionRule, FormulaStrategy, object, tuple[StagedFormulaInput, ...], FrozenTopologyView],
        ResolvedFormulaPlan,
    ]
    compute: Callable[[Sequence[HouseFact], object], FormulaResult | None]
    scale: float | None = None
    floor: float | None = None
    configuration_type: type | None = None

    def __post_init__(self) -> None:
        if self.configuration_type is not None and (
            not isinstance(self.configuration_type, type)
            or not is_dataclass(self.configuration_type)
            or not getattr(self.configuration_type, "__dataclass_params__").frozen
        ):
            raise TypeError("Formula configuration type must be a frozen dataclass")
        for value, label in (
            (self.formula_id, "Formula id"),
            (self.implementation_version, "Formula implementation version"),
        ):
            if type(value) is not str or not value:
                raise ValueError(f"{label} must be nonempty text")
            canonical_json_bytes(value)
        if type(self.min_inputs) is not int or self.min_inputs < 1:
            raise ValueError("Formula min_inputs must be positive")
        if self.confidence_mode not in ("continuous", "categorical", "inherit_input"):
            raise ValueError("Unknown formula confidence mode")
        if not all(
            callable(port)
            for port in (
                self.compile_configuration,
                self.declare_output_contract,
                self.validate_binding,
                self.compute,
            )
        ):
            raise TypeError("Formula needs core compiler, validator and compute ports")
        if self.confidence_mode == "continuous":
            scale, floor = self.scale, self.floor
            if type(scale) not in (int, float) or type(floor) not in (int, float):
                raise ValueError(
                    "Continuous formula requires finite positive scale and [0,1] floor"
                )
            scale = cast(float, scale)
            floor = cast(float, floor)
            try:
                valid = (
                    isfinite(float(scale))
                    and scale > 0
                    and isfinite(float(floor))
                    and 0 <= floor <= 1
                )
            except OverflowError:
                valid = False
            if not valid:
                raise ValueError(
                    "Continuous formula requires finite positive scale and [0,1] floor"
                )
        elif self.scale is not None or self.floor is not None:
            raise ValueError("Noncontinuous formula prohibits scale and floor")


def _freeze(value: object, depth: int, path: str) -> object:
    if value is None or type(value) in (str, int, float, bool):
        return value
    if depth > 8:
        raise StagingFailure(
            "out_of_range", path, "Formula configuration exceeds nesting depth eight", {"max": 8}
        )
    if type(value) in (dict, MappingProxyType):
        value = cast(Mapping[object, object], value)
        if any(type(key) is not str for key in value):
            raise StagingFailure("invalid_type", path, "Formula configuration keys must be text")
        return MappingProxyType(
            {
                key: _freeze(item, depth + 1, f"{path}/{key}")
                for key, item in cast(Mapping[str, object], value).items()
            }
        )
    if type(value) in (list, tuple):
        return tuple(
            _freeze(item, depth + 1, f"{path}/{index}")
            for index, item in enumerate(cast(list[object] | tuple[object, ...], value))
        )
    raise StagingFailure("invalid_type", path, "Formula configuration has an unsupported value")


def freeze_formula_configuration(value: object) -> Mapping[str, object] | None:
    """Enforce the formula-specific JSON shape/size before core compilation.

    Failure pointers are those of the Fusion payload, whose formula configuration is
    `/configuration`.
    """
    if value is None:
        return None
    if type(value) not in (dict, MappingProxyType):
        raise StagingFailure(
            "invalid_type", "/configuration", "Formula configuration must be an object or None"
        )
    frozen = _freeze(value, 1, "/configuration")
    try:
        encoded = canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure(
            "invalid_value", "/configuration", "Formula configuration is not canonical JSON"
        ) from error
    if len(encoded) > 16 * 1024:
        raise StagingFailure(
            "out_of_range",
            "/configuration",
            "Formula configuration exceeds 16 KiB",
            {"max": 16 * 1024},
        )
    return cast(Mapping[str, object], frozen)


class CoreFormulaRegistry:
    """Register only during core bootstrap; resolve from a frozen O(1) map."""

    def __init__(self) -> None:
        self._entries: dict[str, RegisteredFormula] = {}
        self._frozen: Mapping[str, RegisteredFormula] | None = None

    def register(self, formula: RegisteredFormula) -> None:
        if self._frozen is not None:
            raise RuntimeError("Formula registry is frozen")
        formula.__post_init__()
        if formula.formula_id in self._entries:
            raise ValueError("Duplicate core formula id")
        self._entries[formula.formula_id] = formula

    def freeze(self) -> Mapping[str, RegisteredFormula]:
        if self._frozen is None:
            self._frozen = MappingProxyType(dict(self._entries))
        return self._frozen

    def resolve(self, formula_id: str) -> RegisteredFormula:
        if self._frozen is None:
            raise RuntimeError("Formula registry is not frozen")
        try:
            return self._frozen[formula_id]
        except KeyError as error:
            raise ValueError("Formula id is not registered by core") from error


def evaluate_formula_result(
    formula: RegisteredFormula,
    facts: Sequence[HouseFact],
    binding: ResolvedFormulaPlan,
) -> FormulaEvaluation:
    """Execute one staged formula and validate its declared result mode."""
    if any(type(fact) is not HouseFact for fact in facts):
        raise TypeError("Formula inputs require concrete HouseFacts")
    if sum(fact.how.available for fact in facts) < formula.min_inputs:
        return FormulaEvaluation()
    try:
        result = formula.compute(facts, binding.configuration)
        if result is None:
            return FormulaEvaluation()
        value: object
        continued = False
        if formula.confidence_mode == "continuous" and type(result) is ContinuousFormulaResult:
            if type(result.value) is not float or not isfinite(result.value):
                return FormulaEvaluation(contract_violation=True)
            if (
                type(result.dispersion) not in (int, float)
                or not isfinite(float(result.dispersion))
                or result.dispersion < 0
            ):
                return FormulaEvaluation(contract_violation=True)
            assert formula.scale is not None and formula.floor is not None
            confidence = continuous_confidence(result.dispersion, formula.scale, formula.floor)
            value = result.value
        elif formula.confidence_mode == "categorical" and type(result) is CategoricalFormulaResult:
            if (
                type(result.support) not in (int, float)
                or type(result.total) not in (int, float)
                or not isfinite(float(result.support))
                or not isfinite(float(result.total))
                or result.total <= 0
                or not 0 <= result.support <= result.total
            ):
                return FormulaEvaluation(contract_violation=True)
            confidence = categorical_confidence(result.support, result.total)
            value = result.value
            continued = result.continued
        elif formula.confidence_mode == "inherit_input" and type(result) is InheritedFormulaResult:
            index = result.confidence_input_index
            if type(index) is not int or not 0 <= index < len(facts):
                return FormulaEvaluation(contract_violation=True)
            source = facts[index]
            if not source.how.available or source.how.confidence is None:
                return FormulaEvaluation(contract_violation=True)
            confidence = source.how.confidence
            value = result.value
        else:
            return FormulaEvaluation(contract_violation=True)
        frozen = freeze_house_fact_value(value)
        if not _value_matches_contract(frozen.value, binding.output_contract):
            return FormulaEvaluation(contract_violation=True)
        return FormulaEvaluation(frozen.value, confidence, continued=continued)
    except Exception:
        return FormulaEvaluation(contract_violation=True)
