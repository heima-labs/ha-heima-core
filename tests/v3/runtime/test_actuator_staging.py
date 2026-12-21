"""Candidate Actuator inventory resolves spatial and channel contracts."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    compose_recovery_generation_handoff,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_staging import stage_sensor_candidates
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms


def _channel(name="on_off", *, hold_scope="channel"):
    return ActuatorChannel(name, "light", "light_state_v1", "ha_light_v1", hold_scope)


def _binding(*, complete=True):
    return CoreChannelBinding(
        "light", "light_state_v1", "ha_light_v1", frozenset({"light"}), complete
    )


def _actuator(**changes):
    return replace(
        ActuatorDefinition(
            "lamp", "light.lamp", Location("room", room_id="living"), channels=(_channel(),)
        ),
        **changes,
    )


def _stage(*actuators, bindings=None, names=None):
    rooms = stage_test_rooms(
        (
            Room("living", "living", "Living", 0),
            Room("bed", "bed", "Bedroom", 0),
            Room("yard", "yard", "Yard", 0, "exterior"),
        ),
        ha_area_names={},
    )
    topology = stage_topology(
        (
            Opening("window", "living", "window", "east"),
            Opening("inner", "living", "window", "east", "bed", "Inner window"),
            Opening("passage", "living", "passage", None, "bed"),
        ),
        rooms=rooms,
    )
    return stage_actuators(
        tuple(actuators),
        rooms=rooms,
        zones=stage_zones((), (), rooms=rooms),
        topology=topology,
        ha_entity_names=names or {"light.lamp": "Lamp", "switch.plug": "Plug"},
        core_bindings=(_binding(),) if bindings is None else bindings,
    )


@pytest.mark.spec("CA4-212/S6")
def test_core_catalog_rejects_duplicate_adapter_id():
    other = CoreChannelBinding(
        "switch", "switch_state_v1", "ha_light_v1", frozenset({"switch"}), True
    )
    with pytest.raises(StagingFailure) as error:
        _stage(bindings=(_binding(), other))
    assert error.value.code == "duplicate"


def test_valid_actuator_resolves_recovery_and_weather_identity():
    actuator = _actuator(opening_id="window", power_recovery_policy="reconcile", is_external=None)
    candidate = _stage(actuator)
    assert candidate.by_id["lamp"] is actuator
    assert candidate.weather_exposed["lamp"] is True
    assert len(candidate.recovery_channels) == 1
    channel = candidate.recovery_channels[0]
    assert (channel.actuator_id, channel.controlled_channel, channel.power_recovery_policy) == (
        "lamp",
        "on_off",
        "reconcile",
    )
    assert len(channel.execution_semantic_fingerprint) == 64
    assert candidate.semantic_fingerprints["lamp"] == channel.execution_semantic_fingerprint
    with pytest.raises(TypeError):
        candidate.semantic_fingerprints["lamp"] = "altered"


@pytest.mark.parametrize(
    "changes,match",
    [
        ({"opening_id": "missing"}, "Opening"),
        ({"opening_id": "passage"}, "passage"),
        ({"opening_id": "inner", "is_external": True}, "exterior"),
        ({"opening_id": "window", "where": Location("room", room_id="bed")}, "belong"),
        ({"where": Location("room", room_id="unknown")}, "Room"),
        ({"entity_id": "light.absent"}, "snapshot"),
    ],
)
def test_spatial_and_ha_endpoint_gates(changes, match):
    with pytest.raises(ValueError, match=match):
        _stage(_actuator(**changes))


@pytest.mark.spec("CA4-216/S12")
def test_stale_opening_choice_is_a_field_bound_staging_error():
    with pytest.raises(StagingFailure) as caught:
        _stage(_actuator(opening_id="stale"))
    assert caught.value.as_error().as_dict() == {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": "lamp",
        "field_path": "/opening_id",
        "code": "unknown_reference",
        "params": {},
    }


def test_duplicate_ids_endpoints_channels_and_effective_names_rejected():
    with pytest.raises(ValueError, match="Duplicate Actuator"):
        _stage(_actuator(), _actuator(actuator_id="other"))
    with pytest.raises(ValueError, match="Duplicate controlled channel"):
        _stage(_actuator(channels=(_channel(), _channel())))
    with pytest.raises(ValueError, match="Duplicate explicit Actuator name"):
        _stage(
            _actuator(display_name="Lamp"),
            _actuator(
                actuator_id="plug", entity_id="switch.plug", display_name=" lamp ", channels=()
            ),
        )


@pytest.mark.spec("CA4-215/S5")
@pytest.mark.parametrize(
    "actuators,field_path",
    [
        ((_actuator(), _actuator(entity_id="switch.plug")), "/actuator_id"),
        ((_actuator(), _actuator(actuator_id="other")), "/entity_id"),
    ],
)
def test_duplicate_actuator_identity_errors_bind_to_the_field(actuators, field_path):
    with pytest.raises(StagingFailure) as caught:
        _stage(*actuators)
    assert caught.value.as_error().field_path == field_path


def test_live_ha_fallback_name_does_not_constrain_explicit_names():
    candidate = _stage(
        _actuator(),
        _actuator(actuator_id="plug", entity_id="switch.plug", display_name="Lamp", channels=()),
    )
    assert len(candidate.by_id) == 2


@pytest.mark.spec("CA4-212/S5")
def test_channel_requires_compatible_core_binding_and_channel_hold_scope():
    with pytest.raises(ValueError, match="compatible core binding"):
        _stage(_actuator(), bindings=())
    with pytest.raises(ValueError, match="compatible core binding"):
        _stage(_actuator(entity_id="climate.hvac"), names={"climate.hvac": "HVAC"})
    with pytest.raises(ValueError, match="channel hold scope"):
        _stage(
            _actuator(channels=(_channel(hold_scope="changed_facets"),)),
            bindings=(_binding(complete=False),),
        )
    with pytest.raises(ValueError, match="channel hold scope"):
        _stage(_actuator(channels=(_channel(hold_scope="changed_facets"),)))


def test_observation_only_actuator_can_have_no_channels():
    candidate = _stage(_actuator(channels=(), power_recovery_policy="never"))
    assert candidate.recovery_channels == ()
    assert candidate.weather_exposed["lamp"] is False
    assert len(candidate.semantic_fingerprints["lamp"]) == 64


def test_display_only_actuator_change_preserves_execution_fingerprint():
    original = _stage(_actuator()).semantic_fingerprints["lamp"]
    renamed = _stage(_actuator(display_name="Reading lamp"), names={"light.lamp": "Changed"})
    assert renamed.semantic_fingerprints["lamp"] == original
    assert (
        _stage(_actuator(entity_id="switch.plug", channels=())).semantic_fingerprints["lamp"]
        != original
    )


def test_recovery_fingerprint_changes_with_weather_and_hold_semantics():
    original = _stage(_actuator()).recovery_channels[0].execution_semantic_fingerprint
    weather = _stage(_actuator(opening_id="window")).recovery_channels[0]
    sheltered = _stage(_actuator(opening_id="window", is_external=False)).recovery_channels[0]
    held = _stage(_actuator(hold_duration=Window(90))).recovery_channels[0]
    assert weather.execution_semantic_fingerprint != original
    assert sheltered.execution_semantic_fingerprint != weather.execution_semantic_fingerprint
    assert held.execution_semantic_fingerprint != original


def test_recovery_fingerprint_changes_with_core_binding_semantics():
    original = _stage(_actuator()).recovery_channels[0].execution_semantic_fingerprint
    changed = _stage(_actuator(), bindings=(_binding(complete=False),))
    assert changed.recovery_channels[0].execution_semantic_fingerprint != original


def test_staged_actuator_channels_feed_generation_recovery_membership():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    sensors = stage_sensor_candidates((), rooms=rooms, zones=zones, topology=topology)
    actuators = stage_actuators(
        (_actuator(power_recovery_policy="require_confirmation"),),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(_binding(),),
    )
    handoff = compose_recovery_generation_handoff(
        "generation-1", sensors, actuators.recovery_channels
    )
    assert handoff.active_channels[0][0] == ("lamp", "on_off")
    assert tuple(member.member_key for member in handoff.observation_set.members) == (
        "lamp/on_off",
    )


@settings(max_examples=25)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789", min_size=1, max_size=15))
def test_property_channel_identity_changes_execution_fingerprint(channel_id):
    left = _stage(_actuator()).recovery_channels[0].execution_semantic_fingerprint
    right = _stage(_actuator(channels=(_channel(channel_id),))).recovery_channels[0]
    if channel_id == "on_off":
        assert right.execution_semantic_fingerprint == left
    else:
        assert right.execution_semantic_fingerprint != left
