"""Variable analyzer routes remain fenced by the installed generation."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_producers import (
    InactiveProducerGeneration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)

WHEN = "2026-10-23T12:00:00.000000+00:00"
CLAIM = StaticStateClaim("room.derived", Location("room", room_id="living"), "layer2.registry")
SOURCE = FactSourceFingerprint("analyzer", "fusion.a", None, "heima", "semantic-v1", None)
ROUTE = "a" * 64


def _prepared(name="g1", source=SOURCE):
    manifest = ComposedGenerationManifest(
        name,
        None,
        tuple(
            LayerGenerationRef(layer, layer + "-id", layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    composition = compose_fact_producers(
        type_claims=(FactTypeClaim(CLAIM.fact_type, CLAIM.owner_id, "state"),),
        state_claims=(CLAIM,),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    return prepare_state_producer_generation(
        manifest,
        composition,
        (),
        variable_registrations=(VariableRouteStateProducerRegistration(CLAIM, source),),
    )


def _build(port, route=ROUTE, value=True, confidence=0.6):
    return port.build(
        value=value,
        when=WHEN,
        correlation_id="cycle",
        confidence=confidence,
        available=confidence is not None,
        route_fingerprint=route,
    ).fact


def test_variable_route_fact_uses_staged_analyzer_source_and_cycle_route():
    prepared = _prepared()
    port = prepared.bind_variable(CLAIM, lambda: prepared)
    fact = _build(port)
    assert (fact.fact_type, fact.where) == (CLAIM.fact_type, CLAIM.where)
    assert (fact.how.source.kind, fact.how.source.source_id) == ("analyzer", "fusion.a")
    assert fact.how.source.configuration_fingerprint == "semantic-v1"
    assert fact.how.source.route_fingerprint == ROUTE
    assert fact.how.source.correlation_id == "cycle"
    assert _build(port, "b" * 64).how.source.route_fingerprint != ROUTE


def test_variable_port_fences_inactive_and_same_id_copy():
    prepared = _prepared()
    active = {"value": None}
    port = prepared.bind_variable(CLAIM, lambda: active["value"])
    with pytest.raises(InactiveProducerGeneration):
        _build(port)
    active["value"] = prepared
    assert _build(port).value is True
    active["value"] = _prepared()
    with pytest.raises(InactiveProducerGeneration):
        _build(port)


def test_variable_registration_rejects_fixed_route_wrong_kind_and_duplicate():
    for source in (replace(SOURCE, kind="sensor"), replace(SOURCE, route_fingerprint="x")):
        with pytest.raises(ValueError, match="analyzer source"):
            VariableRouteStateProducerRegistration(CLAIM, source)
    prepared = _prepared()
    registration = VariableRouteStateProducerRegistration(CLAIM, SOURCE)
    with pytest.raises(ValueError, match="twice"):
        prepare_state_producer_generation(
            prepared.manifest,
            prepared.composition,
            (),
            variable_registrations=(registration, registration),
        )
    with pytest.raises(TypeError, match="tuple"):
        prepare_state_producer_generation(
            prepared.manifest, prepared.composition, (), variable_registrations=[]
        )


def test_variable_binding_and_route_digest_fail_closed():
    prepared = _prepared()
    with pytest.raises(ValueError, match="not prepared"):
        prepared.bind(CLAIM, lambda: prepared)
    with pytest.raises(ValueError, match="not prepared"):
        prepared.bind_variable(
            StaticStateClaim("room.other", CLAIM.where, CLAIM.owner_id), lambda: prepared
        )
    with pytest.raises(TypeError, match="reader"):
        prepared.bind_variable(CLAIM, None)
    port = prepared.bind_variable(CLAIM, lambda: prepared)
    for route in ("a" * 63, "A" * 64, "g" * 64):
        with pytest.raises(ValueError, match="SHA-256"):
            _build(port, route)


@settings(max_examples=20)
@given(st.text(alphabet="0123456789abcdef", min_size=64, max_size=64))
def test_property_hex_routes_are_preserved(route):
    prepared = _prepared()
    port = prepared.bind_variable(CLAIM, lambda: prepared)
    assert _build(port, route).how.source.route_fingerprint == route
