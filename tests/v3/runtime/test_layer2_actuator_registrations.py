"""Layer-2 channel registrations use one staged Actuator claim/source identity."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_channel_state_claims import (
    actuator_channel_state_claim,
    actuator_channel_state_claims,
)
from custom_components.heima.v3.runtime.actuator_channel_state_projection import (
    ChannelStateProjector,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
)
from custom_components.heima.v3.runtime.layer2_actuator_registrations import (
    layer2_actuator_channel_registrations,
)
from tests.v3.support.registry_candidate import definitions as _definitions
from tests.v3.support.registry_candidate import snapshot as _snapshot
from tests.v3.support.registry_candidate import stage as _stage


def _candidate(channels=("on_off",), *, name=None, policy="never"):
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        display_name=name,
        power_recovery_policy=policy,
        channels=tuple(
            ActuatorChannel(channel, "binary", "binary_state_v1", "ha_binary_v1")
            for channel in channels
        ),
    )
    core = CoreChannelBinding(
        "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
    )
    return _stage(
        _definitions(actuators=(actuator,)),
        _snapshot(actuator_entity_names={"light.lamp": "Lamp"}),
        (core,),
    )


def test_zero_one_two_channel_boundaries_and_exact_declared_claims():
    assert layer2_actuator_channel_registrations(_stage()) == ()
    assert layer2_actuator_channel_registrations(_candidate(())) == ()
    one = _candidate()
    registrations = layer2_actuator_channel_registrations(one)
    assert len(registrations) == 1
    assert tuple(record.claim for record in registrations) == actuator_channel_state_claims(
        one.actuators
    )
    two = _candidate(("on_off", "dim"))
    assert tuple(record.claim for record in layer2_actuator_channel_registrations(two)) == (
        actuator_channel_state_claims(two.actuators)
    )


def test_fixed_source_tracks_staged_actuator_execution_semantics():
    plain = _candidate()
    registration = layer2_actuator_channel_registrations(plain)[0]
    assert registration.source.kind == "system"
    assert registration.source.source_id == "layer0.channel_observation"
    assert registration.source.source_type is None
    assert registration.source.actor_type == "heima"
    assert (
        registration.source.configuration_fingerprint
        == plain.actuators.semantic_fingerprints["lamp"]
    )
    assert registration.source.route_fingerprint is None
    assert layer2_actuator_channel_registrations(_candidate(name="My lamp")) == (registration,)
    changed = layer2_actuator_channel_registrations(_candidate(policy="reconcile"))[0]
    assert changed.claim == registration.claim
    assert changed.source.configuration_fingerprint != registration.source.configuration_fingerprint


def test_projector_and_registration_share_the_exact_channel_claim():
    candidate = _candidate()
    (registration,) = layer2_actuator_channel_registrations(candidate)
    actuator = candidate.actuators.actuators[0]
    assert registration.claim == actuator_channel_state_claim(actuator, actuator.channels[0])
    projection = ChannelStateProjector(candidate.actuators).unavailable(
        "lamp",
        "on_off",
        when=EvidenceInstant("2026-10-28T12:00:00.000000+00:00"),
    )
    assert projection.claim == registration.claim


def test_unregistered_channel_and_wrong_candidate_reject():
    candidate = _candidate()
    actuator = candidate.actuators.actuators[0]
    with pytest.raises(ValueError, match="not registered"):
        actuator_channel_state_claim(
            actuator, ActuatorChannel("dim", "binary", "binary_state_v1", "ha_binary_v1")
        )


@settings(max_examples=12, derandomize=True)
@given(st.permutations(("on_off", "dim", "color")))
def test_property_channel_order_keeps_registration_set_and_fingerprint(channels):
    first = _candidate(("on_off", "dim", "color"))
    reordered = _candidate(channels)
    assert layer2_actuator_channel_registrations(first) == (
        layer2_actuator_channel_registrations(reordered)
    )
