"""Exact Layer-0 channel state claims from staged Actuator channels."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime import (
    actuator_channel_state_claims as channel_claims_module,
)
from custom_components.heima.v3.runtime.actuator_channel_state_claims import (
    actuator_channel_state_claims,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones

ROOM = Location("room", room_id="living")
PREFIX = "actuator.channel_state."


def _actuator(actuator_id="lamp", channels=("on_off",)):
    return ActuatorDefinition(
        actuator_id,
        f"light.{actuator_id}",
        ROOM,
        channels=tuple(
            ActuatorChannel(name, "binary", "binary_state_v1", "ha_binary_v1") for name in channels
        ),
    )


def _stage(*actuators):
    rooms = stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    return stage_actuators(
        tuple(actuators),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={f"light.{a.actuator_id}": a.actuator_id for a in actuators},
        core_bindings=(
            CoreChannelBinding(
                "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
            ),
        ),
    )


def test_one_registered_channel_has_specified_full_sha256_identity():
    (claim,) = actuator_channel_state_claims(_stage(_actuator()))
    assert claim.fact_type == (
        PREFIX + "317be802d521e428c45cc93834d1ef801e855c7ca4edaf1e2404a262276d71de"
    )
    assert claim.where == ROOM
    assert claim.owner_id == "layer0.channel_observation"


def test_no_channel_yields_no_stream_and_two_channels_are_distinct():
    assert actuator_channel_state_claims(_stage()) == ()
    assert actuator_channel_state_claims(_stage(_actuator(channels=()))) == ()
    claims = actuator_channel_state_claims(_stage(_actuator(channels=("on_off", "dim"))))
    assert {claim.fact_type for claim in claims} == {
        PREFIX + "317be802d521e428c45cc93834d1ef801e855c7ca4edaf1e2404a262276d71de",
        PREFIX + "513e242a3ce199b0fe048af79741425ca657e993e40e45691302a3b08afcc1c2",
    }


def test_cryptographic_digest_collision_rejects_candidate(monkeypatch):
    class ConstantDigest:
        def hexdigest(self):
            return "0" * 64

    monkeypatch.setattr(channel_claims_module, "sha256", lambda _: ConstantDigest())
    with pytest.raises(ValueError, match="Duplicate Actuator channel-state digest"):
        actuator_channel_state_claims(_stage(_actuator(channels=("on_off", "dim"))))


def test_unstaged_inventory_rejected():
    with pytest.raises(TypeError, match="staged Actuators"):
        actuator_channel_state_claims((_actuator(),))


@settings(max_examples=20)
@given(st.lists(st.sampled_from(("on_off", "dim", "color")), unique=True, max_size=3))
def test_property_channel_order_does_not_change_exact_claim_inventory(channels):
    forward = actuator_channel_state_claims(_stage(_actuator(channels=tuple(channels))))
    backward = actuator_channel_state_claims(_stage(_actuator(channels=tuple(reversed(channels)))))
    assert forward == backward
    assert len(forward) == len(channels)
    assert all(claim.fact_type.startswith(PREFIX) for claim in forward)
