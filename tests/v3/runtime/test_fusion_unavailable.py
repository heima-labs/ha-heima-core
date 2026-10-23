"""Missing Fusion refs use authenticated ephemeral unavailable facts."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_route import fusion_route_fingerprint
from custom_components.heima.v3.runtime.fusion_staging import FactRef, FormulaStrategy, FusionRule
from custom_components.heima.v3.runtime.fusion_unavailable import unavailable_fusion_input
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    InactiveProducerGeneration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)

WHERE = Location("casa")
WHEN = "2026-10-23T12:00:00.000000+00:00"
SENSOR = StaticStateClaim("sensor.value", WHERE, "layer2.registry")
FUSION = StaticStateClaim("fusion.value", WHERE, "layer2.registry")


def _ports():
    manifest = ComposedGenerationManifest(
        "g",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    composition = compose_fact_producers(
        type_claims=(
            FactTypeClaim(SENSOR.fact_type, SENSOR.owner_id, "state"),
            FactTypeClaim(FUSION.fact_type, FUSION.owner_id, "state"),
        ),
        state_claims=(SENSOR, FUSION),
        room_ids=frozenset(),
        zone_ids=frozenset(),
    )
    prepared = prepare_state_producer_generation(
        manifest,
        composition,
        (
            FixedStateProducerRegistration(
                SENSOR, FactSourceFingerprint("sensor", "sensor", None, "heima", "semantic", None)
            ),
        ),
        variable_registrations=(
            VariableRouteStateProducerRegistration(
                FUSION, FactSourceFingerprint("analyzer", "fusion", None, "heima", "semantic", None)
            ),
        ),
    )
    active = {"value": prepared}

    def read():
        return active["value"]

    return prepared, active, prepared.bind(SENSOR, read), prepared.bind_variable(FUSION, read)


@pytest.mark.parametrize("previous", [False, True])
def test_sensor_and_fusion_fallbacks_keep_claim_and_remain_unpublished(previous):
    generation, active, sensor, fusion = _ports()
    coordinator = StateAcceptanceCoordinator(lambda: active["value"], lambda _items: None)
    for claim, producer, kind in ((SENSOR, sensor, "sensor"), (FUSION, fusion, "analyzer")):
        ref = FactRef(claim.fact_type, claim.where, previous)
        fact = unavailable_fusion_input(
            ref, producer, generation, when=WHEN, correlation_id="cycle"
        )
        assert (fact.fact_type, fact.where) == (ref.fact_type, ref.where)
        assert (fact.how.available, fact.how.confidence, fact.value) == (False, None, None)
        assert fact.how.source.kind == kind
        assert fact.how.source.correlation_id == "cycle"
        assert coordinator.current(state_identity_key(ref.fact_type, ref.where)) is None


def test_fusion_fallback_uses_stable_empty_route_and_rejects_wrong_port():
    generation, active, sensor, fusion = _ports()
    ref = FactRef(FUSION.fact_type, WHERE, True)
    first = unavailable_fusion_input(ref, fusion, generation, when=WHEN, correlation_id="first")
    second = unavailable_fusion_input(ref, fusion, generation, when=WHEN, correlation_id="second")
    assert first.how.source.route_fingerprint == second.how.source.route_fingerprint
    assert len(first.how.source.route_fingerprint) == 64
    rule = FusionRule("fusion", (ref,), FormulaStrategy("core.memory"), FUSION.fact_type, WHERE)
    assert first.how.source.route_fingerprint == fusion_route_fingerprint(rule, (first,))
    with pytest.raises(ValueError, match="staged FactRef"):
        unavailable_fusion_input(ref, sensor, generation, when=WHEN, correlation_id="cycle")


def test_fallback_requires_active_generation_and_concrete_port():
    generation, active, sensor, fusion = _ports()
    other_generation, _, _, _ = _ports()
    ref = FactRef(SENSOR.fact_type, WHERE)
    with pytest.raises(TypeError, match="bound state producer"):
        unavailable_fusion_input(ref, object(), generation, when=WHEN, correlation_id="cycle")
    with pytest.raises(InactiveProducerGeneration):
        unavailable_fusion_input(ref, sensor, other_generation, when=WHEN, correlation_id="cycle")
    active["value"] = None
    with pytest.raises(InactiveProducerGeneration):
        unavailable_fusion_input(ref, sensor, generation, when=WHEN, correlation_id="cycle")


@settings(max_examples=12)
@given(st.text(max_size=20))
def test_property_fallback_correlation_does_not_change_source_identity(correlation):
    generation, active, sensor, fusion = _ports()
    ref = FactRef(FUSION.fact_type, WHERE)
    first = unavailable_fusion_input(ref, fusion, generation, when=WHEN, correlation_id=correlation)
    second = unavailable_fusion_input(ref, fusion, generation, when=WHEN, correlation_id="other")
    assert first.how.source.route_fingerprint == second.how.source.route_fingerprint
    assert first.how.source.correlation_id == correlation
