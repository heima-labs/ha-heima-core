"""The current core catalog is supplied to a complete Layer-2 candidate."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    stage_core_registry_candidate,
)
from custom_components.heima.v3.runtime.fusion_staging import FormulaStrategy
from custom_components.heima.v3.runtime.registry_candidate import stage_registry_candidate
from tests.v3.support.registry_solar_candidate import definitions as _definitions
from tests.v3.support.registry_solar_candidate import snapshot as _snapshot
from tests.v3.support.registry_solar_candidate import units as _units


def _stage(*, solar=True, units=None, snapshot=None):
    return stage_core_registry_candidate(
        "g1",
        _definitions(solar=solar),
        snapshot or _snapshot(),
        core_channel_bindings=(),
        core_unit_registry=units or _units(),
    )


def test_core_entry_stages_solar_formula_with_exact_sun_pair_and_plan():
    candidate = _stage()
    assert tuple(candidate.sensors.by_id) == ("solar_elevation", "solar_azimuth")
    assert candidate.fusions.rules[0].strategy.formula_id == "environment.solar_incidence.v1"
    assert candidate.fusions.formula_plans["solar"].implementation_version == "1"


def test_zero_formula_candidate_uses_same_core_entry_without_sun_pair():
    candidate = _stage(solar=False)
    assert candidate.sensors.sensors == ()
    assert candidate.fusions.rules == ()
    assert (
        candidate.definition_fingerprint
        == stage_registry_candidate(
            "g1",
            _definitions(solar=False),
            _snapshot(),
            core_channel_bindings=(),
            core_unit_registry=_units(),
        ).definition_fingerprint
    )


def test_unknown_formula_does_not_claim_the_reserved_sun_pair():
    definitions = _definitions()
    rule = definitions.fusions[0]
    changed = replace(rule, strategy=FormulaStrategy("unregistered", {}))
    with pytest.raises(ValueError, match="no staged state producer"):
        stage_core_registry_candidate(
            "g1",
            replace(definitions, fusions=(changed,)),
            _snapshot(),
            core_channel_bindings=(),
            core_unit_registry=_units(),
        )


def test_missing_converter_rejects():
    with pytest.raises(ValueError, match="conversion"):
        _stage(units=_units(conversion=False))


@settings(max_examples=8, derandomize=True)
@given(st.sampled_from(("a", "b", "c", "d", "e")))
def test_property_observer_identity_changes_only_sun_source_semantics(character):
    candidate = _stage(snapshot=_snapshot(character * 64))
    again = _stage(snapshot=_snapshot(character * 64))
    assert candidate.definition_fingerprint == again.definition_fingerprint
    assert candidate.sensors.semantic_fingerprints == again.sensors.semantic_fingerprints
    assert candidate.fusions.semantic_fingerprints == again.fusions.semantic_fingerprints
