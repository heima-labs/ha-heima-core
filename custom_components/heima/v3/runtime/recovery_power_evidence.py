"""CA4-151 power-event evidence from one frozen recovery observation set."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet

type PowerRecoveryCause = Literal["declared_sensor", "baseline_pattern"]


@dataclass(frozen=True, slots=True)
class PowerRecoveryObservation:
    observation_set: RecoveryObservationSet
    baselined_members: frozenset[RecoveryObservationMember]
    unavailable_or_changed_at_first_read: frozenset[RecoveryObservationMember]
    power_off_to_on_during_downtime: bool

    def __post_init__(self) -> None:
        RecoveryObservationSet.__post_init__(self.observation_set)
        if (
            type(self.baselined_members) is not frozenset
            or type(self.unavailable_or_changed_at_first_read) is not frozenset
        ):
            raise TypeError("Power evidence needs immutable member sets")
        members = set(self.observation_set.members)
        if not self.baselined_members <= members:
            raise ValueError("Power baseline outside recovery observation set")
        if not self.unavailable_or_changed_at_first_read <= self.baselined_members:
            raise ValueError("Power changes require checkpoint baselines")
        if type(self.power_off_to_on_during_downtime) is not bool:
            raise TypeError("Power transition evidence must be boolean")


def assess_power_recovery_evidence(
    observation: PowerRecoveryObservation, *, after_startup: bool
) -> PowerRecoveryCause | None:
    """Evaluate a validated set snapshot; the count rule owns the policy."""
    observation.__post_init__()
    return assess_power_recovery_counts(
        has_declared_sensor=any(
            member.kind == "power_evidence" for member in observation.observation_set.members
        ),
        power_off_to_on_during_downtime=observation.power_off_to_on_during_downtime,
        baselined_count=len(observation.baselined_members),
        affected_count=len(observation.unavailable_or_changed_at_first_read),
        after_startup=after_startup,
    )


def assess_power_recovery_counts(
    *,
    has_declared_sensor: bool,
    power_off_to_on_during_downtime: bool,
    baselined_count: int,
    affected_count: int,
    after_startup: bool,
) -> PowerRecoveryCause | None:
    """O(1) CA4-151 evidence rule; CA4-152 permits an ID during startup."""
    if any(
        type(value) is not bool
        for value in (has_declared_sensor, power_off_to_on_during_downtime, after_startup)
    ):
        raise TypeError("Power evidence flags must be boolean")
    if (
        type(baselined_count) is not int
        or type(affected_count) is not int
        or not 0 <= affected_count <= baselined_count
    ):
        raise ValueError("Power evidence counts are inconsistent")
    if has_declared_sensor:
        return "declared_sensor" if power_off_to_on_during_downtime else None
    if after_startup and baselined_count and 2 * affected_count >= baselined_count:
        return "baseline_pattern"
    return None
