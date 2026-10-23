"""Core-owned, frozen Formula registry and bounded configuration boundary."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.house_facts import HouseFact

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


@dataclass(frozen=True, slots=True)
class InheritedFormulaResult:
    value: object
    confidence_input_index: int


type FormulaResult = ContinuousFormulaResult | CategoricalFormulaResult | InheritedFormulaResult


@dataclass(frozen=True, slots=True)
class ResolvedFormulaBinding:
    compiled_configuration: object
    permitted_previous_positions: frozenset[int] = frozenset()
    destination_rule: Literal["join", "first_input"] = "join"

    def __post_init__(self) -> None:
        if type(self.permitted_previous_positions) is not frozenset:
            raise TypeError("Formula self-memory positions must be immutable")
        if any(type(index) is not int or index < 0 for index in self.permitted_previous_positions):
            raise ValueError("Formula self-memory positions must be nonnegative integers")
        if self.destination_rule not in ("join", "first_input"):
            raise ValueError("Unknown core Formula destination rule")


@dataclass(frozen=True, slots=True)
class RegisteredFormula:
    formula_id: str
    implementation_version: str
    min_inputs: int
    confidence_mode: FormulaConfidenceMode
    compile_configuration: Callable[[Mapping[str, object] | None], object]
    validate_binding: Callable[[object, object, object], ResolvedFormulaBinding]
    compute: Callable[[Sequence[HouseFact], object], FormulaResult | None]
    scale: float | None = None
    floor: float | None = None

    def __post_init__(self) -> None:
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
            for port in (self.compile_configuration, self.validate_binding, self.compute)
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


def _freeze(value: object, depth: int) -> object:
    if value is None or type(value) in (str, int, float, bool):
        return value
    if depth > 8:
        raise ValueError("Formula configuration exceeds nesting depth eight")
    if type(value) in (dict, MappingProxyType):
        value = cast(Mapping[object, object], value)
        if any(type(key) is not str for key in value):
            raise ValueError("Formula configuration keys must be text")
        return MappingProxyType({key: _freeze(item, depth + 1) for key, item in value.items()})
    if type(value) in (list, tuple):
        return tuple(
            _freeze(item, depth + 1) for item in cast(list[object] | tuple[object, ...], value)
        )
    raise ValueError("Formula configuration has an unsupported value")


def freeze_formula_configuration(value: object) -> Mapping[str, object] | None:
    """Enforce the formula-specific JSON shape/size before core compilation."""
    if value is None:
        return None
    if type(value) not in (dict, MappingProxyType):
        raise TypeError("Formula configuration must be an object or None")
    encoded = canonical_json_bytes(value)
    if len(encoded) > 16 * 1024:
        raise ValueError("Formula configuration exceeds 16 KiB")
    frozen = _freeze(value, 1)
    return cast(Mapping[str, object], frozen)


class CoreFormulaRegistry:
    """Register only during core bootstrap; resolve from a frozen O(1) map."""

    def __init__(self) -> None:
        self._entries: dict[str, RegisteredFormula] = {}
        self._frozen: Mapping[str, RegisteredFormula] | None = None

    def register(self, formula: RegisteredFormula) -> None:
        if self._frozen is not None:
            raise RuntimeError("Formula registry is frozen")
        if type(formula) is not RegisteredFormula:
            raise TypeError("Core formula registry requires a concrete registration")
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
