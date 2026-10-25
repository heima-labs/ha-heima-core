"""Closed physical-evidence configuration compilation before Fusion binding."""

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.formula_registry import (
    RegisteredFormula,
    ResolvedFormulaPlan,
    evaluate_formula_result,
)
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    PhysicalEvidenceBinding,
    PhysicalEvidenceWeightedConfig,
    ResolvedPhysicalEvidenceBinding,
    ResolvedPhysicalEvidencePlan,
    compile_physical_evidence_configuration,
    compute_physical_evidence,
)


def _payload():
    return {
        "bindings": [
            {
                "input_index": 0,
                "role": "primary",
                "true_weight": 2.0,
                "false_weight": 1.0,
                "required_for_false": True,
            },
            {
                "input_index": 1,
                "role": "supporting",
                "true_weight": 1.0,
                "false_weight": 0.0,
                "required_for_false": False,
            },
        ],
        "true_threshold": 2.5,
        "false_threshold": 1.0,
    }


def test_compiles_detached_exact_configuration():
    payload = _payload()
    compiled = compile_physical_evidence_configuration(payload)
    assert type(compiled) is PhysicalEvidenceWeightedConfig
    assert tuple(item.input_index for item in compiled.bindings) == (0, 1)
    payload["bindings"][0]["true_weight"] = 99
    assert compiled.bindings[0].true_weight == 2.0
    with pytest.raises(FrozenInstanceError):
        compiled.true_threshold = 1.0


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda item: item.update(extra=1), "wrong fields"),
        (lambda item: item.update(bindings=[]), "nonempty"),
        (lambda item: item["bindings"][1].update(input_index=0), "unique"),
        (lambda item: item["bindings"][0].update(input_index=True), "unique"),
        (lambda item: item["bindings"][0].update(role="observer"), "unknown role"),
        (lambda item: item["bindings"][0].update(required_for_false=1), "boolean"),
        (lambda item: item["bindings"][0].update(true_weight=0), "positive range"),
        (lambda item: item["bindings"][0].update(false_weight=-1), "positive range"),
        (lambda item: item["bindings"][0].update(false_weight=0), "positive false weight"),
        (lambda item: item.update(true_threshold=3.1), "exceeds configured"),
        (lambda item: item.update(false_threshold=1.1), "exceeds configured"),
        (
            lambda item: (
                item["bindings"][0].update(true_weight=1e308),
                item["bindings"][1].update(true_weight=1e308),
                item.update(true_threshold=1e308),
            ),
            "total must be finite",
        ),
    ],
)
def test_rejects_invalid_shape_and_bounds(change, message):
    payload = _payload()
    change(payload)
    with pytest.raises(ValueError, match=message):
        compile_physical_evidence_configuration(payload)


@settings(max_examples=20)
@given(st.floats(min_value=0.01, max_value=100, allow_nan=False, allow_infinity=False))
def test_property_positive_single_weight_accepts_equal_threshold(weight):
    payload = _payload()
    payload["bindings"] = [payload["bindings"][0]]
    payload["bindings"][0]["true_weight"] = weight
    payload["true_threshold"] = weight
    compiled = compile_physical_evidence_configuration(payload)
    assert compiled.true_threshold == compiled.bindings[0].true_weight


def _fact(value, confidence=1.0):
    return build_house_fact(
        fact_type="occupancy.evidence.motion.s",
        value=value if confidence is not None else None,
        where=Location("room", room_id="living"),
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence,
        available=confidence is not None,
    ).fact


def _plan(*groups, true_threshold=1.5, false_threshold=1.0, required=()):
    return ResolvedPhysicalEvidencePlan(
        tuple(
            ResolvedPhysicalEvidenceBinding(
                PhysicalEvidenceBinding(
                    index, "primary" if index == 0 else "supporting", 1.0, 1.0, group in required
                ),
                "immediate" if index == 0 else "corroborating",
                group,
            )
            for index, group in enumerate(groups)
        ),
        true_threshold,
        false_threshold,
    )


def test_immediate_primary_with_zero_confidence_still_returns_true():
    result = compute_physical_evidence((_fact(True, 0.0),), _plan("g", true_threshold=1.0))
    assert result.value is True
    assert (result.support, result.total) == (0.0, 1.0)


def test_correlated_siblings_count_once_and_conflict_discards_group():
    plan = _plan("same", "same", "other", true_threshold=1.5)
    same = compute_physical_evidence((_fact(True, 0.4), _fact(True, 0.8), _fact(True, 0.9)), plan)
    assert same.value is True and same.support == pytest.approx(1.7) and same.total == 2.0
    conflict = compute_physical_evidence((_fact(True), _fact(False), _fact(True, 0.9)), plan)
    assert conflict is None


def test_false_requires_each_group_and_total_counts_all_retained_votes():
    plan = _plan("required", "other", true_threshold=2.0, required=("required",))
    assert compute_physical_evidence((_fact(None, None), _fact(False)), plan) is None
    result = compute_physical_evidence((_fact(False), _fact(False, 0.5)), plan)
    assert (result.value, result.support, result.total) == (False, 1.5, 2.0)


def test_immediate_true_total_includes_opposing_retained_vote():
    plan = _plan("primary", "opponent", true_threshold=2.0)
    result = compute_physical_evidence((_fact(True, 0.2), _fact(False)), plan)
    assert (result.value, result.support, result.total) == (True, 0.2, 2.0)


def test_available_non_boolean_is_formula_contract_violation():
    contract = FactValueContract("boolean")
    formula = RegisteredFormula(
        "physical_evidence.weighted_evidence",
        "1",
        1,
        "categorical",
        compile_physical_evidence_configuration,
        lambda _compiled, _partial: contract,
        lambda _rule, _strategy, plan, _contracts: ResolvedFormulaPlan(plan, contract),
        compute_physical_evidence,
    )
    result = evaluate_formula_result(
        formula, (_fact("yes"),), ResolvedFormulaPlan(_plan("g", true_threshold=1.0), contract)
    )
    assert not result.available and result.contract_violation
