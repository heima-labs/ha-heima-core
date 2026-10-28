"""C1 generation-scoped Recovery membership from resolved Layer-2 declarations."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.recovery_observations import RecoveryObservationMember
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    ResolvedRecoveryChannel,
    compose_recovery_generation_handoff,
)
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.sensor_staging import mapped as _mapped
from tests.v3.support.sensor_staging import stage as _stage


def channel(actuator, controlled, policy="reconcile", fingerprint="fp-a"):
    return ResolvedRecoveryChannel(actuator, controlled, policy, fingerprint)


def test_complete_candidate_includes_only_opted_in_channels_and_declared_sensors():
    sensors = _stage(
        SensorDefinition(_mapped("ordinary"), Location("casa"), "sensor.ordinary"),
        SensorDefinition(
            _mapped("observed"),
            Location("room", room_id="living"),
            "sensor.observed",
            recovery_observation="observed",
        ),
        SensorDefinition(
            _mapped("power"),
            Location("casa"),
            "sensor.power",
            recovery_observation="power_evidence",
        ),
    )
    handoff = compose_recovery_generation_handoff(
        "generation-a",
        sensors,
        (
            channel("light.a", "main"),
            channel("light.a", "accent"),
            channel("blind.a", "position", "require_confirmation", "fp-b"),
            channel("switch.a", "outlet", "never", "fp-c"),
        ),
    )
    assert handoff.observation_set.generation_id == "generation-a"
    assert handoff.observation_set.members == (
        RecoveryObservationMember("blind.a/position", "actuator_channel"),
        RecoveryObservationMember("light.a/accent", "actuator_channel"),
        RecoveryObservationMember("light.a/main", "actuator_channel"),
        RecoveryObservationMember("power", "power_evidence"),
        RecoveryObservationMember("observed", "sensor"),
    )
    assert handoff.active_channels == (
        (("blind.a", "position"), ("fp-b", "require_confirmation")),
        (("light.a", "accent"), ("fp-a", "reconcile")),
        (("light.a", "main"), ("fp-a", "reconcile")),
    )


def test_empty_candidate_has_empty_set_and_no_target_identities():
    handoff = compose_recovery_generation_handoff("empty", _stage(), ())
    assert handoff.observation_set.members == ()
    assert handoff.active_channels == ()


@pytest.mark.parametrize(
    "channels, message",
    [
        ((channel("a", "main"), channel("a", "main")), "Duplicate resolved"),
        ((channel("a", "main"), channel("a", "other", "never")), "inconsistent"),
        ((channel("a", "main"), channel("a", "other", fingerprint="different")), "inconsistent"),
        ((channel("a/b", "c"), channel("a", "b/c")), "unique"),
    ],
)
def test_invalid_or_ambiguous_resolved_actuator_members_are_rejected(channels, message):
    with pytest.raises(ValueError, match=message):
        compose_recovery_generation_handoff("generation-a", _stage(), channels)


@settings(max_examples=30)
@given(st.lists(st.booleans(), max_size=20))
def test_member_and_target_counts_equal_all_opted_in_channels(policies):
    channels = tuple(
        channel(f"actuator-{index}", "main", "reconcile" if opted_in else "never")
        for index, opted_in in enumerate(policies)
    )
    handoff = compose_recovery_generation_handoff("generation-a", _stage(), channels)
    assert len(handoff.observation_set.members) == sum(policies)
    assert len(handoff.active_channels) == sum(policies)
