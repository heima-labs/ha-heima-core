"""Fusion source registrations freeze rule semantics but leave input routes open."""

from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.layer2_fusion_registrations import (
    layer2_fusion_registrations,
)
from tests.v3.support.registry_candidate import definitions as _definitions
from tests.v3.support.registry_candidate import sensor as _sensor
from tests.v3.support.registry_candidate import stage as _stage
from tests.v3.support.registry_solar_candidate import stage as _solar_stage

ROOM = Location("room", room_id="living")


def _ordinary(fusion_id="copy"):
    rule = FusionRule(fusion_id, (FactRef("lab.status", ROOM),), DirectStrategy(), "lab.copy", ROOM)
    return _stage(_definitions(sensors=(_sensor(),), fusions=(rule,)))


def test_zero_one_and_solar_formula_registration_counts():
    assert layer2_fusion_registrations(_stage()) == ()
    one = layer2_fusion_registrations(_ordinary())
    assert len(one) == 1 and one[0].source.source_id == "copy"
    solar = layer2_fusion_registrations(_solar_stage())
    assert len(solar) == 1
    assert solar[0].source.source_id == "solar"
    assert solar[0].claim.fact_type == "environment.solar_incidence_proxy.shade"


def test_fusion_source_is_variable_analyzer_with_exact_execution_identity():
    candidate = _ordinary()
    registration = layer2_fusion_registrations(candidate)[0]
    source = registration.source
    assert source.kind == "analyzer"
    assert source.source_id == "copy"
    assert source.actor_type == "heima"
    assert source.configuration_fingerprint == candidate.fusions.semantic_fingerprints["copy"]
    assert source.route_fingerprint is None
    assert registration.claim in candidate.producers.state_claims


def test_unchanged_rule_has_stable_registration():
    assert layer2_fusion_registrations(_ordinary()) == layer2_fusion_registrations(_ordinary())


@settings(max_examples=12, derandomize=True)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_property_stable_fusion_id_tracks_source_identity(fusion_id):
    candidate = _ordinary(fusion_id)
    record = layer2_fusion_registrations(candidate)[0]
    assert record.source.source_id == fusion_id
    assert (
        record.source.configuration_fingerprint
        == candidate.fusions.semantic_fingerprints[fusion_id]
    )
