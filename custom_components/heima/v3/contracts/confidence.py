"""Layer-1 closed confidence functions shared by every producer."""

from collections.abc import Sequence
from math import isfinite
from typing import Literal, cast


def _finite_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    number = cast(int | float, value)
    try:
        return isfinite(number)
    except OverflowError:
        return False


def _unit_number(value: object) -> bool:
    return _finite_number(value) and 0 <= cast(int | float, value) <= 1


def categorical_confidence(count_best_outcome: float, total_observations: float) -> float:
    if (
        not _finite_number(count_best_outcome)
        or not _finite_number(total_observations)
        or total_observations <= 0
        or not 0 <= count_best_outcome <= total_observations
    ):
        raise ValueError("invalid categorical confidence population")
    return count_best_outcome / total_observations


def continuous_confidence(dispersion: float, scale: float, floor: float) -> float:
    if (
        not _finite_number(dispersion)
        or not _finite_number(scale)
        or not _unit_number(floor)
        or dispersion < 0
        or scale <= 0
    ):
        raise ValueError("invalid continuous confidence parameters")
    return max(floor, 1.0 - dispersion / scale)


def combined_confidence(confidences: Sequence[float], combinator: Literal["min", "max"]) -> float:
    if (
        combinator not in ("min", "max")
        or not confidences
        or any(not _unit_number(confidence) for confidence in confidences)
    ):
        raise ValueError("invalid combined confidence inputs")
    return min(confidences) if combinator == "min" else max(confidences)
