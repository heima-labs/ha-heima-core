"""Staged Layer-2 producer signatures for exact consumer bindings."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.registry_producer_signatures import (
    registry_producer_signatures,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.room_builders import stage_test_registry_candidate

WHERE = Location("room", room_id="living")


def _stage(*, reliability=1.0, display_name=None, with_fusion=True):
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        WHERE,
        "lab.status",
        reliability=reliability,
        display_name=display_name,
    )
    rules = (
        (
            FusionRule(
                "derived", (FactRef("lab.status", WHERE),), DirectStrategy(), "lab.derived", WHERE
            ),
        )
        if with_fusion
        else ()
    )
    definitions = RegistryDefinitions(
        rooms=(Room("living", "living", "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=(sensor,),
        fusions=rules,
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return stage_test_registry_candidate("g1", definitions, snapshot, core_channel_bindings=())


def test_signatures_include_exact_sensor_fusion_and_core_claims():
    candidate = _stage()
    signatures = registry_producer_signatures(candidate)
    assert set(signatures) == {
        ("lab.status", WHERE),
        ("lab.derived", WHERE),
        ("household.guest_stay", Location("casa")),
        ("household.planned_absence", Location("casa")),
        ("presence.household", Location("casa")),
        ("occupancy.physical", Location("casa")),
    }
    assert all(
        signature.value_contract == FactValueContract("boolean")
        for key, signature in signatures.items()
        if key[0] in ("lab.status", "lab.derived", "presence.household")
    )
    assert (
        signatures[("lab.status", WHERE)].execution_fingerprint
        == candidate.sensors.semantic_fingerprints["status"]
    )
    assert (
        signatures[("lab.derived", WHERE)].execution_fingerprint
        == candidate.fusions.semantic_fingerprints["derived"]
    )
    with pytest.raises(TypeError):
        signatures[("other", WHERE)] = signatures[("lab.status", WHERE)]


def test_signature_extraction_uses_staged_semantics_not_presentation():
    baseline = registry_producer_signatures(_stage())
    renamed = registry_producer_signatures(_stage(display_name="Status"))
    changed = registry_producer_signatures(_stage(reliability=0.5))
    key = ("lab.status", WHERE)
    assert baseline[key] == renamed[key]
    assert baseline[key].value_contract == changed[key].value_contract
    assert baseline[key].execution_fingerprint != changed[key].execution_fingerprint


@settings(max_examples=12, derandomize=True)
@given(st.booleans())
def test_property_optional_fusion_adds_only_its_own_claim(with_fusion):
    signatures = registry_producer_signatures(_stage(with_fusion=with_fusion))
    assert ("lab.status", WHERE) in signatures
    assert (("lab.derived", WHERE) in signatures) is with_fusion
    assert ("household.planned_absence", Location("casa")) in signatures
