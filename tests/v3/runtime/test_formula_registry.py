"""Core formula registration and bounded immutable configuration."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.formula_registry import (
    CategoricalFormulaResult,
    ContinuousFormulaResult,
    CoreFormulaRegistry,
    InheritedFormulaResult,
    RegisteredFormula,
    ResolvedFormulaPlan,
    evaluate_formula_result,
    freeze_formula_configuration,
)


def _formula(formula_id="core.test", **changes):
    fields = {
        "formula_id": formula_id,
        "implementation_version": "1",
        "min_inputs": 1,
        "confidence_mode": "inherit_input",
        "compile_configuration": lambda value: value,
        "declare_output_contract": lambda _compiled, _partial: FactValueContract("boolean"),
        "validate_binding": lambda _rule, _strategy, compiled, _contracts: ResolvedFormulaPlan(
            compiled, FactValueContract("boolean")
        ),
        "compute": lambda _facts, _compiled: None,
    }
    fields.update(changes)
    return RegisteredFormula(**fields)


def _fact(value=2, *, available=True, confidence=0.75):
    return build_house_fact(
        fact_type="room.numeric",
        value=value if available else None,
        where=Location("room", room_id="living"),
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence if available else None,
        available=available,
    ).fact


def _evaluate(formula, *facts, contract=None):
    return evaluate_formula_result(
        formula, facts, ResolvedFormulaPlan(None, contract or FactValueContract("boolean"))
    )


def test_runtime_rejects_value_outside_declared_output_contract():
    formula = _formula(compute=lambda _facts, _config: InheritedFormulaResult(1, 0))
    result = _evaluate(formula, _fact())
    assert not result.available and result.contract_violation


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


def test_formula_result_modes_and_unavailable_floor():
    available, missing = _fact(), _fact(available=False)
    inherited = _formula(compute=lambda _facts, _plan: InheritedFormulaResult(True, 0))
    assert _evaluate(inherited, available).confidence == 0.75
    assert not _evaluate(inherited, missing).available
    assert not _evaluate(inherited, missing).contract_violation
    assert _evaluate(_formula(compute=lambda *_args: None), available).confidence is None
    continuous = _formula(
        confidence_mode="continuous",
        scale=10.0,
        floor=0.2,
        compute=lambda _facts, _plan: ContinuousFormulaResult(12.0, 3.0),
    )
    assert (
        _evaluate(
            continuous, available, contract=FactValueContract("numeric", canonical_unit="1")
        ).confidence
        == 0.7
    )
    categorical = _formula(
        confidence_mode="categorical",
        compute=lambda _facts, _plan: CategoricalFormulaResult("open", 2, 4),
    )
    assert (
        _evaluate(
            categorical, available, contract=FactValueContract("categorical", ("open",))
        ).confidence
        == 0.5
    )


@pytest.mark.parametrize(
    "mode,result",
    [
        ("inherit_input", InheritedFormulaResult(True, 1)),
        ("inherit_input", InheritedFormulaResult(True, -1)),
        ("inherit_input", InheritedFormulaResult(True, True)),
        ("continuous", ContinuousFormulaResult(True, 0)),
        ("continuous", ContinuousFormulaResult(2.0, -1)),
        ("continuous", ContinuousFormulaResult(float("nan"), 0)),
        ("categorical", CategoricalFormulaResult("x", 2, 1)),
        ("categorical", CategoricalFormulaResult("x", 0, 0)),
        ("categorical", CategoricalFormulaResult("x", True, 1)),
        ("categorical", CategoricalFormulaResult({"x": object()}, 1, 1)),
        ("inherit_input", CategoricalFormulaResult("x", 1, 1)),
    ],
)
def test_formula_result_contract_violations_are_unavailable(mode, result):
    options = {"scale": 1.0, "floor": 0.0} if mode == "continuous" else {}
    formula = _formula(confidence_mode=mode, compute=lambda *_args: result, **options)
    evaluation = _evaluate(formula, _fact())
    assert not evaluation.available
    assert evaluation.contract_violation


def test_formula_inherited_confidence_requires_available_selected_input():
    formula = _formula(compute=lambda *_args: InheritedFormulaResult(True, 1))
    evaluation = _evaluate(formula, _fact(), _fact(available=False))
    assert evaluation.contract_violation


def test_formula_receives_ordered_complete_inputs_above_available_floor():
    seen = []

    def compute(facts, _plan):
        seen.append(tuple((fact.value, fact.how.available) for fact in facts))
        return InheritedFormulaResult("derived", 0)

    formula = _formula(min_inputs=1, compute=compute)
    evaluation = _evaluate(
        formula,
        _fact(5),
        _fact(available=False),
        contract=FactValueContract("categorical", ("derived",)),
    )
    assert evaluation.available
    assert seen == [((5, True), (None, False))]


def test_formula_compute_failure_becomes_unavailable_contract_violation():
    def broken(_facts, _plan):
        raise RuntimeError("core formula failed")

    evaluation = _evaluate(_formula(compute=broken), _fact())
    assert not evaluation.available
    assert evaluation.contract_violation


@settings(max_examples=30)
@given(st.floats(min_value=0, max_value=1, allow_nan=False))
def test_property_inherited_confidence_is_unchanged(confidence):
    formula = _formula(compute=lambda *_args: InheritedFormulaResult(True, 0))
    assert _evaluate(formula, _fact(confidence=confidence)).confidence == confidence
