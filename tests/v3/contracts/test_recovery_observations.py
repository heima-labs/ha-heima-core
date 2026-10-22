"""Generation-scoped Recovery membership received from Layer 2."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    RecoveryObservationSet,
    build_recovery_observation_set,
)


def test_canonical_set_is_detached_ordered_and_generation_scoped():
    sensor = RecoveryObservationMember("sensor.one", "sensor")
    channel = RecoveryObservationMember("blind/front", "actuator_channel")
    first = build_recovery_observation_set("generation-a", (sensor, channel))
    reversed_input = build_recovery_observation_set("generation-a", (channel, sensor))
    different_generation = build_recovery_observation_set("generation-b", (sensor, channel))
    assert first == reversed_input
    assert first.members == (channel, sensor)
    assert first.fingerprint != different_generation.fingerprint
    with pytest.raises(ValueError, match="fingerprint"):
        RecoveryObservationSet("generation-a", first.members, "fake")


def test_duplicate_and_second_power_evidence_rejected():
    sensor = RecoveryObservationMember("sensor.one", "sensor")
    with pytest.raises(ValueError, match="unique"):
        build_recovery_observation_set("generation", (sensor, sensor))
    with pytest.raises(ValueError, match="one power-evidence"):
        build_recovery_observation_set(
            "generation",
            (
                RecoveryObservationMember("ups.one", "power_evidence"),
                RecoveryObservationMember("ups.two", "power_evidence"),
            ),
        )


@pytest.mark.parametrize("key", ["", "blind", "blind/", "/front", "a/b/c"])
def test_actuator_channel_key_requires_two_nonempty_parts(key):
    with pytest.raises(ValueError):
        RecoveryObservationMember(key, "actuator_channel")


@settings(max_examples=40)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=6), unique=True, max_size=20))
def test_generated_sensor_members_preserve_exact_membership(keys):
    members = tuple(RecoveryObservationMember(key, "sensor") for key in keys)
    observation_set = build_recovery_observation_set("generation", members)
    assert {member.member_key for member in observation_set.members} == set(keys)
    assert len(observation_set.members) == len(keys)
