"""Layer-2 candidate staging shares one spatial and HA snapshot across owners."""

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
)
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition


def _definitions(**changes):
    baseline = RegistryDefinitions(
        rooms=(Room("living", None, "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=(),
        fusions=(),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    return replace(baseline, **changes)


def _snapshot(**changes):
    baseline = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return replace(baseline, **changes)


def _stage(definitions=None, snapshot=None, bindings=()):
    return stage_registry_candidate(
        "g1",
        _definitions() if definitions is None else definitions,
        _snapshot() if snapshot is None else snapshot,
        core_channel_bindings=bindings,
    )


def _sensor(fact_type="lab.status", *, observation="none"):
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        Location("room", room_id="living"),
        fact_type,
        recovery_observation=observation,
    )


def test_empty_candidate_reserves_three_household_claims_without_activation():
    candidate = _stage()
    claims = {(claim.fact_type, claim.where) for claim in candidate.producers.state_claims}
    assert claims == {
        ("presence.household", Location("casa")),
        ("household.guest_stay", Location("casa")),
        ("household.planned_absence", Location("casa")),
    }
    assert candidate.fusions.rules == ()
    assert candidate.recovery.observation_set.generation_id == "g1"
    assert candidate.recovery.observation_set.members == ()
    assert candidate.person_producers.initial_unavailable_claim is not None


def test_person_sensor_actuator_and_recovery_share_one_staged_generation():
    channel = ActuatorChannel("on_off", "binary", "binary_state_v1", "ha_binary_v1")
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        channels=(channel,),
        power_recovery_policy="reconcile",
    )
    core = CoreChannelBinding(
        "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
    )
    definitions = _definitions(
        persons=(Person("p1", "resident", None),),
        sensors=(_sensor(observation="observed"),),
        actuators=(actuator,),
    )
    snapshot = _snapshot(
        person_sources=(HAPersonSource("p1", "person.alex", 1),),
        actuator_entity_names={"light.lamp": "Lamp"},
    )
    candidate = _stage(definitions, snapshot, (core,))
    assert candidate.fusions.evaluation_order == ("presence.household",)
    assert len(candidate.sensors.sensors) == 2
    assert candidate.person_producers.initial_unavailable_claim is None
    assert {
        (member.kind, member.member_key) for member in candidate.recovery.observation_set.members
    } == {("sensor", "status"), ("actuator_channel", "lamp/on_off")}
    assert len(candidate.recovery.active_channels) == 1


def test_candidate_rejects_admin_household_claim_without_partial_result():
    with pytest.raises(ValueError, match="core-derived"):
        _stage(
            _definitions(
                sensors=(replace(_sensor("household.guest_stay"), where=Location("casa")),)
            )
        )


def test_candidate_rejects_admin_fusion_household_claim():
    rule = FusionRule(
        "guest_override",
        (FactRef("household.planned_absence", Location("casa")),),
        DirectStrategy(),
        "household.guest_stay",
        Location("casa"),
    )
    with pytest.raises(ValueError, match="core-derived"):
        _stage(_definitions(fusions=(rule,)))


def test_candidate_rejects_missing_ha_person_source():
    with pytest.raises(ValueError, match="absent"):
        _stage(_definitions(persons=(Person("p1", "resident", None),)))


def test_fusion_can_read_core_declared_context_in_same_candidate():
    rule = FusionRule(
        "context_copy",
        (FactRef("household.guest_stay", Location("casa")),),
        DirectStrategy(),
        "lab.guest_context",
        Location("casa"),
    )
    candidate = _stage(_definitions(fusions=(rule,)))
    assert candidate.fusions.evaluation_order == ("context_copy",)
    assert candidate.producers is candidate.fusions.producers
    assert (
        sum(claim.fact_type == "household.guest_stay" for claim in candidate.producers.state_claims)
        == 1
    )


@given(st.integers(min_value=0, max_value=6))
def test_tracked_resident_count_controls_core_household_rule(count):
    ids = tuple(f"p{index}" for index in range(count))
    definitions = _definitions(
        persons=tuple(Person(person_id, "resident", None) for person_id in ids)
    )
    snapshot = _snapshot(
        person_sources=tuple(
            HAPersonSource(person_id, f"person.member_{index}", 1)
            for index, person_id in enumerate(ids)
        )
    )
    candidate = _stage(definitions, snapshot)
    assert len(candidate.sensors.sensors) == count
    assert len(candidate.fusions.rules) == int(count > 0)
    assert (candidate.person_producers.initial_unavailable_claim is not None) is (count == 0)
