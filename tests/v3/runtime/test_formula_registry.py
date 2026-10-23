"""Core formula registration and bounded immutable configuration."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.formula_registry import (
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaBinding,
    freeze_formula_configuration,
)


def _formula(formula_id="core.test", **changes):
    fields = {
        "formula_id": formula_id,
        "implementation_version": "1",
        "min_inputs": 1,
        "confidence_mode": "inherit_input",
        "compile_configuration": lambda value: value,
        "validate_binding": lambda _rule, _strategy, compiled: ResolvedFormulaBinding(compiled),
        "compute": lambda _facts, _compiled: None,
    }
    fields.update(changes)
    return RegisteredFormula(**fields)


def test_core_registry_freezes_once_and_rejects_late_or_duplicate_registration():
    registry = CoreFormulaRegistry()
    with pytest.raises(RuntimeError, match="not frozen"):
        registry.resolve("core.test")
    formula = _formula()
    registry.register(formula)
    with pytest.raises(ValueError, match="Duplicate"):
        registry.register(_formula())
    frozen = registry.freeze()
    assert frozen["core.test"] is formula
    assert registry.resolve("core.test") is formula
    assert registry.freeze() is frozen
    with pytest.raises(RuntimeError, match="frozen"):
        registry.register(_formula("core.other"))
    with pytest.raises(ValueError, match="not registered"):
        registry.resolve("core.unknown")


@pytest.mark.parametrize(
    "changes",
    [
        {"min_inputs": 0},
        {"min_inputs": True},
        {"implementation_version": ""},
        {"confidence_mode": "other"},
        {"confidence_mode": "continuous", "scale": 0, "floor": 0},
        {"confidence_mode": "continuous", "scale": 1, "floor": 2},
        {"confidence_mode": "categorical", "scale": 1},
    ],
)
def test_invalid_core_registration_rejected(changes):
    with pytest.raises((TypeError, ValueError)):
        _formula(**changes)


def test_configuration_is_bounded_and_deeply_immutable():
    payload = {"a": [{"threshold": 2}], "b": None}
    frozen = freeze_formula_configuration(payload)
    payload["a"][0]["threshold"] = 99
    assert frozen["a"][0]["threshold"] == 2
    with pytest.raises(TypeError):
        frozen["b"] = 2
    with pytest.raises(ValueError, match="16 KiB"):
        freeze_formula_configuration({"long": "x" * 17_000})
    allowed = {}
    current = allowed
    for _ in range(7):
        child = {}
        current["x"] = child
        current = child
    current["value"] = 1
    assert freeze_formula_configuration(allowed)["x"]
    nested = {}
    current = nested
    for _ in range(9):
        child = {}
        current["x"] = child
        current = child
    with pytest.raises(ValueError, match="depth"):
        freeze_formula_configuration(nested)


@settings(max_examples=20)
@given(st.lists(st.integers(min_value=-100, max_value=100), max_size=20))
def test_property_array_order_survives_freeze_and_input_mutation(values):
    payload = {"items": list(values)}
    frozen = freeze_formula_configuration(payload)
    payload["items"].reverse()
    assert frozen["items"] == tuple(values)
