"""Closed physical-evidence configuration compilation before Fusion binding."""

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.physical_evidence_formula import (
    PhysicalEvidenceWeightedConfig,
    compile_physical_evidence_configuration,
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
