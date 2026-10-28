"""The core Formula catalog is frozen before candidate staging."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.numeric_formula_binding import (
    register_core_numeric_formulas,
)


def test_core_formula_bootstrap_installs_exact_current_entries_and_freezes():
    registry = build_core_formula_registry()
    assert registry.resolve("environment.solar_incidence.v1").implementation_version == "1"
    assert set(registry.freeze()) == {
        "numeric.difference.v1",
        "numeric.hysteresis_condition.v1",
        "physical_evidence.weighted_evidence",
        "environment.solar_incidence.v1",
    }
    assert registry.resolve("environment.solar_incidence.v1").implementation_version == "1"
    with pytest.raises(RuntimeError, match="frozen"):
        register_core_numeric_formulas(registry)
    with pytest.raises(ValueError, match="not registered"):
        registry.resolve("unregistered")


@given(
    st.sampled_from(
        (
            "numeric.difference.v1",
            "numeric.hysteresis_condition.v1",
            "physical_evidence.weighted_evidence",
            "environment.solar_incidence.v1",
        )
    )
)
@settings(max_examples=8)
def test_each_core_id_resolves_identically_after_repeated_freeze(formula_id):
    registry = build_core_formula_registry()
    first = registry.freeze()
    assert registry.freeze() is first
    assert registry.resolve(formula_id) is first[formula_id]
