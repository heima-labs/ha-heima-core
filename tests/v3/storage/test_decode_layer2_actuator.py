"""Archived Actuators are reconstructed before fresh Recovery-set staging."""

import json
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    compose_recovery_generation_handoff,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_staging import stage_sensor_candidates
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from custom_components.heima.v3.storage.decode_layer2_actuator import (
    decode_layer2_actuator_definitions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms

CORE = CoreChannelBinding("light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True)


def _archive(policy="reconcile"):
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
        hold_duration=Window(30),
        power_recovery_policy=policy,
    )
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            (),
            (),
            (actuator,),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        core_channel_bindings=(CORE,),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    return archive, actuator


@pytest.mark.parametrize("policy", ["never", "reconcile", "require_confirmation"])
def test_archived_actuator_restages_to_same_recovery_observation_membership(policy):
    archive, actuator = _archive(policy)
    decoded = decode_layer2_actuator_definitions(archive)
    assert decoded.actuators == (actuator,)
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    sensors = stage_sensor_candidates((), rooms=rooms, zones=zones, topology=topology)
    staged = stage_actuators(
        decoded.actuators,
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(CORE,),
    )
    handoff = compose_recovery_generation_handoff("layer2-g1", sensors, staged.recovery_channels)
    expected_members = [] if policy == "never" else [("actuator_channel", "lamp/on_off")]
    assert [
        (member.kind, member.member_key) for member in handoff.observation_set.members
    ] == expected_members
    with pytest.raises(ValueError, match="absent from staging snapshot"):
        stage_actuators(
            decoded.actuators,
            rooms=rooms,
            zones=zones,
            topology=topology,
            ha_entity_names={},
            core_bindings=(CORE,),
        )
    with pytest.raises(ValueError, match="core channel|binding"):
        stage_actuators(
            decoded.actuators,
            rooms=rooms,
            zones=zones,
            topology=topology,
            ha_entity_names={"light.lamp": "Lamp"},
            core_bindings=(),
        )


def _tamper(archive, edit):
    root = json.loads(archive.definitions_bytes)
    edit(root["$fields"]["actuators"][0])
    return replace(archive, definitions_bytes=canonical_json_bytes(root))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda item: item.update({"$type": "unknown"}), "unknown type"),
        (lambda item: item["$fields"].pop("power_recovery_policy"), "field set"),
        (lambda item: item["$fields"].update({"channels": {}}), "channels need an array"),
        (lambda item: item["$fields"]["channels"][0].update({"$type": "unknown"}), "unknown type"),
        (lambda item: item["$fields"].update({"where": {"bad": True}}), "tagged record"),
    ],
)
def test_unknown_actuator_archive_shape_rejects(edit, error):
    archive, _ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_actuator_definitions(_tamper(archive, edit))


@given(st.sampled_from(["never", "reconcile", "require_confirmation"]))
@settings(max_examples=3)
def test_property_recovery_policy_survives_archive_decode(policy):
    archive, actuator = _archive(policy)
    decoded = decode_layer2_actuator_definitions(archive)
    assert decoded.actuators[0].power_recovery_policy == actuator.power_recovery_policy
