"""Composed Layer-2 claim and value-contract impacts on declared consumers."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fact_consumer_impact import FactConsumerBinding
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.registry_fact_consumer_impact import (
    compare_registry_fact_consumers,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition

ROOM = Location("room", room_id="kitchen")
COOKTOP = ("appliance.cooking_heat_source_active.cooktop", ROOM)
OVEN = ("appliance.cooking_heat_source_active.oven", ROOM)
SUMMARY = ("lab.cooking_summary", ROOM)
MODE = ("lab.mode", ROOM)
BOOLEAN = FactValueContract("boolean")


def _sensor(sensor_id, fact_type, *, reliability=1.0, category=False):
    values = {"on": "active"} if category else {"on": True}
    default = "inactive" if category else False
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(f"binary_sensor.{sensor_id}")),
            stage_mapping_interpretation(values, default=default),
        ),
        ROOM,
        fact_type,
        reliability=reliability,
    )


def _stage(*, oven=True, cooktop_reliability=1.0, mode_category=False):
    sensors = [
        _sensor("cooktop", COOKTOP[0], reliability=cooktop_reliability),
        _sensor("mode", MODE[0], category=mode_category),
    ]
    if oven:
        sensors.append(_sensor("oven", OVEN[0]))
    definitions = RegistryDefinitions(
        rooms=(Room("kitchen", None, "Kitchen", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=tuple(sensors),
        fusions=(FusionRule("summary", (FactRef(*COOKTOP),), DirectStrategy(), *SUMMARY),),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("kitchen",)),
    )
    return stage_registry_candidate(
        "generation",
        definitions,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )


def test_per_source_cooking_claim_removed_breaks_only_its_exact_consumer():
    active = _stage()
    candidate = _stage(oven=False)
    bindings = (
        FactConsumerBinding("layer4", "cooktop.use", COOKTOP, BOOLEAN),
        FactConsumerBinding("layer4", "oven.use", OVEN, BOOLEAN),
    )
    entries = compare_registry_fact_consumers(bindings, active, candidate)
    assert [(entry.consumer_id, entry.classification) for entry in entries] == [
        ("oven.use", "breaking")
    ]
    assert "producer missing" in entries[0].cause


def test_changed_contract_breaks_and_upstream_fusion_change_is_semantic_only():
    active = _stage()
    candidate = _stage(cooktop_reliability=0.5, mode_category=True)
    bindings = (
        FactConsumerBinding("layer4", "mode.use", MODE, BOOLEAN),
        FactConsumerBinding("layer5", "summary.use", SUMMARY, BOOLEAN),
    )
    entries = compare_registry_fact_consumers(bindings, active, candidate)
    assert [(entry.consumer_id, entry.classification) for entry in entries] == [
        ("mode.use", "breaking"),
        ("summary.use", "semantic_only"),
    ]
    assert "value contract changed" in entries[0].cause
    assert "upstream execution semantic changed" in entries[1].cause


def test_breaking_takes_priority_over_semantic_for_one_consumer():
    active = _stage()
    candidate = _stage(oven=False, cooktop_reliability=0.5)
    entries = compare_registry_fact_consumers(
        (
            FactConsumerBinding("layer4", "cooking", OVEN, BOOLEAN),
            FactConsumerBinding("layer4", "cooking", SUMMARY, BOOLEAN),
        ),
        active,
        candidate,
    )
    assert len(entries) == 1
    assert entries[0].classification == "breaking"
    assert "producer missing" in entries[0].cause
    assert "upstream execution semantic changed" in entries[0].cause


def test_active_contract_mismatch_is_rejected_before_preview():
    active = _stage()
    with pytest.raises(ValueError, match="active contract"):
        compare_registry_fact_consumers(
            (
                FactConsumerBinding(
                    "layer4", "cooking", COOKTOP, FactValueContract("numeric", canonical_unit="W")
                ),
            ),
            active,
            _stage(),
        )


def test_empty_inventory_and_non_candidate_boundaries():
    active = _stage()
    assert compare_registry_fact_consumers((), active, _stage(oven=False)) == ()
    with pytest.raises(TypeError, match="active registry"):
        compare_registry_fact_consumers((), None, active)
    with pytest.raises(TypeError, match="staged registry"):
        compare_registry_fact_consumers((), active, None)
    with pytest.raises(TypeError, match="immutable binding inventory"):
        compare_registry_fact_consumers([], active, active)


@settings(max_examples=25, deadline=None)
@given(st.booleans(), st.booleans())
def test_generated_independent_cooking_source_and_fusion_changes(oven, changed):
    active = _stage()
    candidate = _stage(oven=oven, cooktop_reliability=0.5 if changed else 1.0)
    bindings = (
        FactConsumerBinding("layer4", "oven.use", OVEN, BOOLEAN),
        FactConsumerBinding("layer5", "summary.use", SUMMARY, BOOLEAN),
    )
    entries = compare_registry_fact_consumers(bindings, active, candidate)
    by_id = {entry.consumer_id: entry.classification for entry in entries}
    assert ("oven.use" in by_id) is (not oven)
    assert ("summary.use" in by_id) is changed
    if changed:
        assert by_id["summary.use"] == "semantic_only"
