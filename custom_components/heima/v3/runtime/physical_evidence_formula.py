"""Closed configuration compiler for the core physical-evidence formula."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from typing import Literal, cast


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
