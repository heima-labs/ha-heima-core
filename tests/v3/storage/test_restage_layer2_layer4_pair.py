"""Lower and semantic archives restage from genuine records in order."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_layer2_layer4_pair import (
    restage_layer2_layer4_pair,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
    stage_layer4_semantic_record,
)
from tests.v3.support.layer4_semantic_record import stage as _stage_semantic
from tests.v3.support.registry_candidate import snapshot as _snapshot
from tests.v3.support.registry_candidate import stage as _stage
from tests.v3.support.semantic_static_candidate import VERSIONS, candidate, room, signal, sleep


def _record(staged):
    return StoredLayerDefinition(staged.ref, staged.definition_bytes)


def _records(definitions=(room(), sleep())):
    layer2 = candidate()
    semantic = _stage_semantic(definitions)
    return (
        _record(stage_layer2_registry_record(layer2)),
        _record(stage_layer4_semantic_record("semantic-g1", semantic)),
    )


def test_genuine_records_restage_in_dependency_order():
    lower, semantic = _records()
    result = restage_layer2_layer4_pair(
        lower,
        semantic,
        _snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_versions=VERSIONS,
        indirect_contracts=(),
    )
    assert result.layer2.definition_fingerprint == lower.ref.definition_fingerprint
    assert result.layer4.candidate.generation_fingerprint == semantic.ref.definition_fingerprint
    assert result.layer4.changed_resolver_ids == ()


def test_current_core_upgrade_is_reported_after_lower_restage():
    lower, semantic = _records()
    result = restage_layer2_layer4_pair(
        lower,
        semantic,
        _snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_versions={**VERSIONS, "room_occupancy": 2},
        indirect_contracts=(),
    )
    assert result.layer4.changed_resolver_ids == ("room",)


def test_current_signal_contract_upgrade_is_reported_after_lower_restage():
    lower = candidate()
    semantic = stage_semantic_static_candidate(
        lower, (room(), sleep()), core_versions=VERSIONS, indirect_contracts=(signal(),)
    )
    result = restage_layer2_layer4_pair(
        _record(stage_layer2_registry_record(lower)),
        _record(stage_layer4_semantic_record("semantic-g1", semantic)),
        _snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_versions=VERSIONS,
        indirect_contracts=(replace(signal(), contract_version=2),),
    )
    assert result.layer4.changed_resolver_ids == ("sleep",)
    assert {
        route.contract_version for route in result.layer4.candidate.signal_routes.by_target.values()
    } == {2}


def test_rejects_missing_lower_claim_before_semantic_restage():
    _, semantic = _records((room(),))
    lower = _record(stage_layer2_registry_record(_stage()))
    with pytest.raises(ValueError, match="Layer-2 state claim"):
        restage_layer2_layer4_pair(
            lower,
            semantic,
            _snapshot(),
            core_channel_bindings=(),
            formulas=build_core_formula_registry(),
            core_versions=VERSIONS,
            indirect_contracts=(),
        )


def test_rejects_corrupt_lower_record_before_semantic_restage():
    lower, semantic = _records()
    corrupt = replace(lower, definition_bytes=lower.definition_bytes + b" ")
    with pytest.raises(ValueError, match="fingerprint"):
        restage_layer2_layer4_pair(
            corrupt,
            semantic,
            _snapshot(),
            core_channel_bindings=(),
            formulas=build_core_formula_registry(),
            core_versions=VERSIONS,
            indirect_contracts=(),
        )


@settings(max_examples=8)
@given(reverse=st.booleans())
def test_definition_order_yields_the_same_restage_identity(reverse):
    definitions = (room(), sleep())
    lower, semantic = _records(tuple(reversed(definitions)) if reverse else definitions)
    result = restage_layer2_layer4_pair(
        lower,
        semantic,
        _snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_versions=VERSIONS,
        indirect_contracts=(),
    )
    assert result.layer4.changed_resolver_ids == ()
    assert result.layer4.candidate.generation_fingerprint == semantic.ref.definition_fingerprint
