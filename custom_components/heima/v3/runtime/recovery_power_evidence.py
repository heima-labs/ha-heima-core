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
    """Return evidence only after startup; episode confirmation is a separate owner."""
    observation.__post_init__()
    if type(after_startup) is not bool:
        raise TypeError("Startup completion must be boolean")
    if not after_startup:
        return None
    has_declared_sensor = any(
        member.kind == "power_evidence" for member in observation.observation_set.members
    )
    if has_declared_sensor:
        return "declared_sensor" if observation.power_off_to_on_during_downtime else None
    count = len(observation.baselined_members)
    if count and 2 * len(observation.unavailable_or_changed_at_first_read) >= count:
        return "baseline_pattern"
    return None
