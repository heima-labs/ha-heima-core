"""Power evidence uses declared membership and exact baseline denominator."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.recovery_power_evidence import (
    PowerRecoveryObservation,
    assess_power_recovery_evidence,
)


def observation(count, affected, *, with_power_sensor=False, transition=False):
    sensors = tuple(
        RecoveryObservationMember(f"sensor.{index}", "sensor") for index in range(count)
    )
    power = (RecoveryObservationMember("power.ups", "power_evidence"),) if with_power_sensor else ()
    return PowerRecoveryObservation(
        build_recovery_observation_set("generation-a", sensors + power),
        frozenset(sensors),
        frozenset(sensors[:affected]),
        transition,
    )


@pytest.mark.parametrize(
    ("count", "affected", "expected"),
    [
        (0, 0, None),
        (1, 0, None),
        (1, 1, "baseline_pattern"),
        (4, 1, None),
        (4, 2, "baseline_pattern"),
        (100, 49, None),
        (100, 50, "baseline_pattern"),
    ],
)
def test_pattern_uses_only_members_with_baselines(count, affected, expected):
    assert (
        assess_power_recovery_evidence(observation(count, affected), after_startup=True) == expected
    )


def test_declared_power_sensor_disables_pattern_fallback():
    assert (
        assess_power_recovery_evidence(
            observation(4, 4, with_power_sensor=True), after_startup=True
        )
        is None
    )
    assert assess_power_recovery_evidence(observation(4, 4), after_startup=False) is None
    assert (
        assess_power_recovery_evidence(
            observation(4, 0, with_power_sensor=True, transition=True), after_startup=True
        )
        == "declared_sensor"
    )
    assert (
        assess_power_recovery_evidence(
            observation(4, 4, with_power_sensor=True, transition=True), after_startup=False
        )
        == "declared_sensor"
    )


def test_unbaselined_or_outside_member_cannot_be_power_pattern_evidence():
    original = observation(2, 0)
    outsider = RecoveryObservationMember("not-declared", "sensor")
    with pytest.raises(ValueError, match="outside"):
        PowerRecoveryObservation(
            original.observation_set, frozenset({outsider}), frozenset(), False
        )
    with pytest.raises(ValueError, match="require checkpoint baselines"):
        PowerRecoveryObservation(
            original.observation_set,
            frozenset(),
            frozenset({original.observation_set.members[0]}),
            False,
        )


@settings(max_examples=50)
@given(st.integers(min_value=1, max_value=100), st.integers(min_value=0, max_value=100))
def test_adding_affected_baselined_members_cannot_remove_power_pattern(count, supplied):
    affected = min(count, supplied)
    cause = assess_power_recovery_evidence(observation(count, affected), after_startup=True)
    if cause is not None:
        assert (
            assess_power_recovery_evidence(observation(count, count), after_startup=True)
            == "baseline_pattern"
        )
