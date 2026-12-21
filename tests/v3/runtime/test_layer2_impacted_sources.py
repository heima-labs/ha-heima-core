"""Transitive Fusion semantics in cross-layer fact-consumer impact."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fact_consumer_impact import FactConsumerBinding
from custom_components.heima.v3.runtime.fact_consumer_inventory import (
    aggregate_fact_consumer_impacts,
)
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.layer2_impacted_sources import (
    impacted_layer2_fact_sources,
)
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
DERIVED = ("lab.derived", WHERE)


def _stage(
    *,
    reliability=1.0,
    unrelated_reliability=1.0,
    display_name=None,
    status_value=True,
    with_fusion=True,
    fusion_delay=None,
):
    source = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation(
                {"on": status_value},
                default="inactive" if isinstance(status_value, str) else False,
            ),
        ),
        WHERE,
        "lab.status",
        reliability=reliability,
        display_name=display_name,
    )
    unrelated = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("other", StateReadBinding("binary_sensor.other")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        WHERE,
        "lab.other",
        reliability=unrelated_reliability,
    )
    rules = (
        (
            FusionRule(
                "derived",
                (FactRef("lab.status", WHERE),),
                DirectStrategy(),
                *DERIVED,
                stability=fusion_delay,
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
        sensors=(source, unrelated),
        fusions=rules,
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return stage_test_registry_candidate("g1", definitions, snapshot, core_channel_bindings=())


def _impact(active, candidate):
    old = registry_producer_signatures(active)
    binding = FactConsumerBinding(
        "layer5", "reaction.derived", DERIVED, old[DERIVED].value_contract
    )
    current = registry_producer_signatures(candidate)
    impacted = impacted_layer2_fact_sources(active, candidate)
    return aggregate_fact_consumer_impacts((binding,), old, current, impacted_source_keys=impacted)


@pytest.mark.parametrize(
    ("change", "classification"),
    [
        ({}, None),
        ({"display_name": "Status"}, None),
        ({"unrelated_reliability": 0.5}, None),
        ({"reliability": 0.5}, "semantic_only"),
        ({"fusion_delay": Window(1)}, "semantic_only"),
        ({"status_value": "active"}, "breaking"),
        ({"with_fusion": False}, "breaking"),
    ],
)
def test_transitive_fusion_impact_decision_table(change, classification):
    active = _stage()
    candidate = _stage(**change)
    own = registry_producer_signatures(candidate)
    old = registry_producer_signatures(active)
    entries = _impact(active, candidate)
    assert (entries[0].classification if entries else None) == classification
    if change == {"reliability": 0.5}:
        assert old[DERIVED] == own[DERIVED]
        assert "execution semantic changed" in entries[0].cause
    if change == {"status_value": "active"}:
        assert "value contract changed" in entries[0].cause


def test_impacted_sources_do_not_mutate_staged_signatures():
    active = _stage()
    candidate = _stage(reliability=0.5)
    own = registry_producer_signatures(candidate)
    impacted = impacted_layer2_fact_sources(active, candidate)
    assert impacted == frozenset((DERIVED,))
    assert registry_producer_signatures(candidate) == own


def test_new_fusion_source_is_exposed_without_an_active_source_signature():
    active = _stage(with_fusion=False)
    candidate = _stage()
    assert DERIVED in impacted_layer2_fact_sources(active, candidate)


@settings(max_examples=20, derandomize=True)
@given(st.floats(min_value=0.1, max_value=1.0, allow_nan=False, allow_infinity=False))
def test_property_fusion_semantics_follow_only_its_upstream_sensor(reliability):
    active = _stage()
    candidate = _stage(reliability=reliability)
    entries = _impact(active, candidate)
    assert (entries == ()) is (reliability == 1.0)
    if entries:
        assert entries[0].classification == "semantic_only"
