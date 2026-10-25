"""Core numeric formula computations obey unavailable and confidence rules."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.formula_registry import InheritedFormulaResult
from custom_components.heima.v3.runtime.numeric_formula_binding import (
    compile_numeric_difference,
    compile_numeric_hysteresis,
    compute_numeric_difference,
    compute_numeric_hysteresis,
)

WHERE = Location("room", room_id="living")
DIFFERENCE = compile_numeric_difference({"source_unit": "°C"})
ABOVE = compile_numeric_hysteresis(
    {
        "source_unit": "°C",
        "direction": "above",
        "entry_threshold": 400,
        "exit_threshold": 300,
    }
)
BELOW = compile_numeric_hysteresis(
    {
        "source_unit": "°C",
        "direction": "below",
        "entry_threshold": 300,
        "exit_threshold": 400,
    }
)


def _fact(value, *, available=True, confidence=0.8):
    return build_house_fact(
        fact_type="lab.value",
        value=value if available else None,
        where=WHERE,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence if available else None,
        available=available,
    ).fact


@pytest.mark.parametrize(
    "first_confidence, second_confidence, selected",
    [(0.4, 0.8, 0), (0.8, 0.4, 1), (0.5, 0.5, 0)],
)
def test_difference_uses_lower_confidence_and_minuend_tie(
    first_confidence, second_confidence, selected
):
    result = compute_numeric_difference(
        (_fact(26.0, confidence=first_confidence), _fact(22.5, confidence=second_confidence)),
        DIFFERENCE,
    )
    assert result == InheritedFormulaResult(3.5, selected)


@pytest.mark.parametrize("first, second", [(None, 22.5), (26.0, None), (True, 22.5)])
def test_difference_abstains_on_unavailable_or_wrong_numeric_value(first, second):
    left = _fact(first, available=first is not None)
    right = _fact(second, available=second is not None)
    assert compute_numeric_difference((left, right), DIFFERENCE) is None


@pytest.mark.parametrize(
    "configuration, value, result",
    [
        (ABOVE, 400, True),
        (ABOVE, 300, False),
        (BELOW, 300, True),
        (BELOW, 400, False),
    ],
)
def test_hysteresis_boundaries_ignore_unavailable_memory(configuration, value, result):
    assert compute_numeric_hysteresis(
        (_fact(value), _fact(None, available=False)), configuration
    ) == InheritedFormulaResult(result, 0)


@pytest.mark.parametrize(
    "current_confidence, memory_confidence, selected",
    [(0.4, 0.8, 0), (0.8, 0.4, 1), (0.5, 0.5, 0)],
)
def test_hysteresis_middle_inherits_lower_confidence_with_numeric_tie(
    current_confidence, memory_confidence, selected
):
    assert compute_numeric_hysteresis(
        (_fact(350, confidence=current_confidence), _fact(True, confidence=memory_confidence)),
        ABOVE,
    ) == InheritedFormulaResult(True, selected)


def test_hysteresis_never_uses_memory_without_current_source_or_valid_memory():
    assert compute_numeric_hysteresis((_fact(None, available=False), _fact(True)), ABOVE) is None
    assert compute_numeric_hysteresis((_fact(350), _fact(None, available=False)), ABOVE) is None
    assert compute_numeric_hysteresis((_fact(350), _fact("true")), ABOVE) is None


@given(st.integers(min_value=-1000, max_value=300), st.booleans())
@settings(max_examples=20)
def test_property_above_exit_region_is_false_independent_of_memory(value, memory):
    assert compute_numeric_hysteresis(
        (_fact(value), _fact(memory)), ABOVE
    ) == InheritedFormulaResult(False, 0)
