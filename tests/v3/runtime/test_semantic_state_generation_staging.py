"""Exact semantic claim composition and fenced state producer preparation."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import SemanticInputBinding
from custom_components.heima.v3.runtime.semantic_state_generation_staging import (
    stage_semantic_state_generation,
)
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.runtime.state_producers import InactiveProducerGeneration
from tests.v3.runtime.test_registry_candidate import _definitions, _sensor, _stage
from tests.v3.runtime.test_semantic_static_candidate import (
    VERSIONS,
    candidate,
    definition,
    room,
    sleep,
)

WHEN = EvidenceInstant("2026-10-27T12:00:00.000000+00:00")
FP = "a" * 64


def manifest(layer2_fingerprint: str, layer4_fingerprint: str = FP, layer2_id: str = "g1"):
    return ComposedGenerationManifest(
        "composed",
        None,
        tuple(
            LayerGenerationRef(
                layer,
                layer2_id if layer == "layer2" else layer + "-id",
                layer2_fingerprint
                if layer == "layer2"
                else layer4_fingerprint
                if layer == "layer4"
                else layer + "-fp",
            )
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )


def staged(definitions=None):
    lower = candidate()
    semantic = stage_semantic_static_candidate(
        lower,
        (room(), sleep()) if definitions is None else definitions,
        core_versions=VERSIONS,
        indirect_contracts=(),
    )
    return lower, semantic


def prepare(lower, semantic, *, fingerprints=None, manifest_override=None):
    return stage_semantic_state_generation(
        lower,
        semantic,
        manifest(lower.definition_fingerprint) if manifest_override is None else manifest_override,
        semantic_generation_fingerprint=FP,
        resolver_execution_fingerprints={"room": FP, "sleep": "b" * 64}
        if fingerprints is None
        else fingerprints,
    )


def test_exact_composition_and_fenced_semantic_ports():
    lower, semantic = staged()
    prepared = prepare(lower, semantic)
    assert prepared.composition.state_claims == lower.producers.state_claims + semantic.state_claims
    assert {claim.fact_type for claim in prepared.semantic_claims} == {
        "occupancy",
        "activity.sleeping",
    }
    active = prepared.producers
    port = active.bind(semantic.state_claims[0], lambda: active)
    fact = port.build(value="present", when=WHEN, correlation_id="cycle", confidence=1.0).fact
    assert fact.how.source.kind == "semantic_resolver"
    assert fact.how.source.source_id == "room"
    assert fact.how.source.configuration_fingerprint == FP
    inactive = active.bind(semantic.state_claims[0], lambda: None)
    with pytest.raises(InactiveProducerGeneration):
        inactive.build(value="present", when=WHEN, correlation_id="cycle", confidence=1.0)


def test_manifest_and_fingerprint_inventory_must_match_candidate():
    lower, semantic = staged()
    with pytest.raises(ValueError, match="Layer-2 generation id"):
        prepare(
            lower,
            semantic,
            manifest_override=manifest(lower.definition_fingerprint, layer2_id="old"),
        )
    with pytest.raises(ValueError, match="Layer-2 fingerprint"):
        prepare(lower, semantic, manifest_override=manifest("wrong"))
    with pytest.raises(ValueError, match="Layer-4 fingerprint"):
        prepare(lower, semantic, manifest_override=manifest(lower.definition_fingerprint, "other"))
    with pytest.raises(ValueError, match="SHA-256"):
        stage_semantic_state_generation(
            lower,
            semantic,
            manifest(lower.definition_fingerprint, "g" * 64),
            semantic_generation_fingerprint="g" * 64,
            resolver_execution_fingerprints={"room": FP, "sleep": FP},
        )
    with pytest.raises(ValueError, match="resolver fingerprints"):
        prepare(lower, semantic, fingerprints={"room": FP})
    with pytest.raises(ValueError, match="resolver fingerprints"):
        prepare(lower, semantic, fingerprints={"room": FP, "sleep": FP, "extra": FP})
    with pytest.raises(ValueError, match="SHA-256"):
        prepare(lower, semantic, fingerprints={"room": "not-a-digest", "sleep": FP})
    with pytest.raises(ValueError, match="SHA-256"):
        prepare(lower, semantic, fingerprints={"room": "a" * 63, "sleep": FP})


def test_empty_semantic_generation_has_only_layer2_claims_and_no_ports():
    lower, semantic = staged(())
    prepared = prepare(lower, semantic, fingerprints={})
    assert prepared.composition.state_claims == lower.producers.state_claims
    assert prepared.semantic_claims == ()
    with pytest.raises(ValueError, match="not prepared"):
        prepared.producers.bind(lower.producers.state_claims[0], lambda: prepared.producers)


def test_casa_transition_events_share_exact_semantic_owner():
    casa = Location("casa")
    presence = definition(
        "presence",
        "presence",
        casa,
        (SemanticInputBinding("household", "layer2", "presence.household", casa),),
    )
    lower, semantic = staged((presence,))
    prepared = prepare(lower, semantic, fingerprints={"presence": FP})
    assert {
        event.fact_type
        for event in prepared.composition.event_claims
        if event.owner_id == "layer4.semantic_resolver"
    } == {"presence.departure", "presence.return"}
    assert (
        prepared.composition.event_by_key[("presence.return", casa)].owner_id
        == "layer4.semantic_resolver"
    )


def test_invalid_snapshot_shapes_reject_before_preparation():
    lower, semantic = staged()
    with pytest.raises(TypeError, match="candidates"):
        stage_semantic_state_generation(
            object(),
            semantic,
            manifest(lower.definition_fingerprint),
            semantic_generation_fingerprint=FP,
            resolver_execution_fingerprints={"room": FP, "sleep": FP},
        )
    with pytest.raises(TypeError, match="mapping"):
        stage_semantic_state_generation(
            lower,
            semantic,
            manifest(lower.definition_fingerprint),
            semantic_generation_fingerprint=FP,
            resolver_execution_fingerprints=None,
        )


def test_competing_layer2_type_claim_rejects_semantic_generation():
    casa = Location("casa")
    lower = _stage(_definitions(sensors=(_sensor("presence"),)))
    presence = definition(
        "presence",
        "presence",
        casa,
        (SemanticInputBinding("household", "layer2", "presence.household", casa),),
    )
    semantic = stage_semantic_static_candidate(
        lower, (presence,), core_versions=VERSIONS, indirect_contracts=()
    )
    with pytest.raises(ValueError, match="Overlapping fact claims"):
        prepare(lower, semantic, fingerprints={"presence": FP})


@settings(max_examples=12, deadline=None)
@given(st.booleans())
def test_definition_order_does_not_change_exact_claim_inventory(reverse):
    lower, semantic = staged((sleep(), room()) if reverse else (room(), sleep()))
    prepared = prepare(lower, semantic)
    assert prepared.semantic_claims == semantic.state_claims
    assert len(prepared.composition.state_claims) == len(lower.producers.state_claims) + 2
