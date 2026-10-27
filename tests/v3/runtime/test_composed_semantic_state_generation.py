"""Complete Layer-2 and Layer-4 registration assembly before activation."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.composed_semantic_state_generation import (
    assemble_composed_semantic_state_generation,
)
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    InactiveProducerGeneration,
    VariableRouteStateProducerRegistration,
)
from tests.v3.runtime.test_registry_candidate import _definitions, _sensor, _stage
from tests.v3.runtime.test_semantic_state_generation_staging import prepare, staged
from tests.v3.runtime.test_semantic_static_candidate import VERSIONS, room


def lower_registrations(lower):
    return tuple(
        FixedStateProducerRegistration(
            claim,
            FactSourceFingerprint(
                "sensor" if claim.owner_id == "layer2.sensor" else "system",
                claim.fact_type,
                None,
                "heima",
                "c" * 64,
                None,
            ),
        )
        for claim in lower.producers.state_claims
    )


def test_complete_generation_binds_both_layers_to_one_fence():
    lower, semantic = staged()
    partial = prepare(lower, semantic)
    combined = assemble_composed_semantic_state_generation(partial, lower_registrations(lower))
    assert combined.composition is partial.composition
    assert combined.manifest is partial.producers.manifest
    active = {"value": combined}
    lower_port = combined.bind(lower.producers.state_claims[0], lambda: active["value"])
    semantic_port = combined.bind(semantic.state_claims[0], lambda: active["value"])
    assert lower_port.registration.claim == lower.producers.state_claims[0]
    assert semantic_port.registration.source.kind == "semantic_resolver"
    active["value"] = None
    with pytest.raises(InactiveProducerGeneration):
        lower_port.require_generation(combined)
    with pytest.raises(InactiveProducerGeneration):
        semantic_port.require_generation(combined)


def test_missing_extra_duplicate_and_cross_layer_registrations_reject():
    lower, semantic = staged()
    partial = prepare(lower, semantic)
    registrations = lower_registrations(lower)
    with pytest.raises(ValueError, match="exact Layer-2"):
        assemble_composed_semantic_state_generation(partial, registrations[:-1])
    with pytest.raises(ValueError, match="exact Layer-2"):
        assemble_composed_semantic_state_generation(partial, registrations + registrations[:1])
    with pytest.raises(ValueError, match="exact Layer-2"):
        assemble_composed_semantic_state_generation(
            partial, registrations + partial.semantic_registrations[:1]
        )
    with pytest.raises(TypeError, match="immutable"):
        assemble_composed_semantic_state_generation(partial, list(registrations))


def test_empty_semantic_claims_still_require_complete_lower_inventory():
    lower, semantic = staged(())
    partial = prepare(lower, semantic)
    combined = assemble_composed_semantic_state_generation(partial, lower_registrations(lower))
    assert len(combined.composition.state_claims) == len(lower.producers.state_claims)
    with pytest.raises(ValueError, match="exact Layer-2"):
        assemble_composed_semantic_state_generation(partial, ())


def test_fusion_variable_route_and_semantic_fixed_route_share_one_generation():
    where = Location("room", room_id="living")
    fusion = FusionRule(
        "fusion", (FactRef("raw", where),), DirectStrategy(), "occupancy.physical", where
    )
    lower = _stage(_definitions(sensors=(_sensor("raw"),), fusions=(fusion,)))
    semantic = stage_semantic_static_candidate(
        lower, (room(),), core_versions=VERSIONS, indirect_contracts=()
    )
    partial = prepare(lower, semantic)
    fusion_claim = next(
        claim for claim in lower.producers.state_claims if claim.fact_type == "occupancy.physical"
    )
    variable = VariableRouteStateProducerRegistration(
        fusion_claim,
        FactSourceFingerprint("analyzer", "fusion", None, "heima", "d" * 64, None),
    )
    fixed = tuple(
        registration
        for registration in lower_registrations(lower)
        if registration.claim != fusion_claim
    )
    combined = assemble_composed_semantic_state_generation(
        partial, fixed, layer2_variable=(variable,)
    )
    assert combined.bind_variable(fusion_claim, lambda: combined).registration == variable
    assert (
        combined.bind(semantic.state_claims[0], lambda: combined).registration.claim
        == (semantic.state_claims[0])
    )
    with pytest.raises(ValueError, match="exact Layer-2"):
        assemble_composed_semantic_state_generation(
            partial, lower_registrations(lower), layer2_variable=(variable,)
        )


@settings(max_examples=12, deadline=None)
@given(st.permutations((0, 1, 2, 3)))
def test_lower_registration_order_does_not_change_claim_coverage(order):
    lower, semantic = staged()
    partial = prepare(lower, semantic)
    registrations = lower_registrations(lower)
    assert len(registrations) == 4
    combined = assemble_composed_semantic_state_generation(
        partial, tuple(registrations[index] for index in order)
    )
    for claim in partial.composition.state_claims:
        assert combined.bind(claim, lambda: combined).registration.claim == claim
