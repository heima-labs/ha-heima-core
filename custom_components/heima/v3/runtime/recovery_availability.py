"""O(1) availability and settling part of Layer-0 Recovery classification."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from ..contracts.instants import EvidenceInstant, parse_instant

type AvailabilityRecoveryState = Literal[
    "normal", "startup_recovery", "degraded_recovery", "recovery_settling"
]

_STARTUP_LIMIT = timedelta(seconds=60)
_SETTLING_LIMIT = timedelta(seconds=120)


@dataclass(frozen=True, slots=True)
class RecoveryAvailabilityInput:
    started_at: EvidenceInstant
    observed_at: EvidenceInstant
    member_count: int
    unread_count: int
    unavailable_count: int
    last_availability_transition_at: EvidenceInstant | None
    previous_state: AvailabilityRecoveryState = "startup_recovery"
    settling_since: EvidenceInstant | None = None

    def __post_init__(self) -> None:
        started = parse_instant(self.started_at)
        observed = parse_instant(self.observed_at)
        if observed < started:
            raise ValueError("Recovery observation precedes process start")
        if any(
            type(value) is not int or value < 0
            for value in (self.member_count, self.unread_count, self.unavailable_count)
        ):
            raise ValueError("Recovery counters require nonnegative integers")
        if self.unread_count > self.unavailable_count or self.unavailable_count > self.member_count:
            raise ValueError("Recovery counters are inconsistent")
        if self.previous_state not in (
            "normal",
            "startup_recovery",
            "degraded_recovery",
            "recovery_settling",
        ):
            raise ValueError("Unknown recovery availability state")
        for instant in (self.last_availability_transition_at, self.settling_since):
            if instant is not None and not started <= parse_instant(instant) <= observed:
                raise ValueError("Recovery transition is outside process time")
        if (self.previous_state == "recovery_settling") != (self.settling_since is not None):
            raise ValueError("Settling state requires exactly one start instant")


@dataclass(frozen=True, slots=True)
class RecoveryAvailabilityResult:
    state: AvailabilityRecoveryState
    settling_since: EvidenceInstant | None


def assess_recovery_availability(inputs: RecoveryAvailabilityInput) -> RecoveryAvailabilityResult:
    """Classify from intake-maintained counters; power evidence is a separate rule."""
    inputs.__post_init__()
    now = parse_instant(inputs.observed_at)
    started = parse_instant(inputs.started_at)
    degraded = inputs.unavailable_count >= max(2, (inputs.member_count + 1) // 2)
    if inputs.previous_state == "startup_recovery":
        if inputs.unread_count > 0 and now - started < _STARTUP_LIMIT:
            return RecoveryAvailabilityResult("startup_recovery", None)
        if degraded:
            return RecoveryAvailabilityResult("degraded_recovery", None)
        return RecoveryAvailabilityResult("recovery_settling", inputs.observed_at)
    if degraded:
        return RecoveryAvailabilityResult("degraded_recovery", None)
    if inputs.previous_state == "degraded_recovery":
        return RecoveryAvailabilityResult("recovery_settling", inputs.observed_at)
    if inputs.previous_state == "normal":
        return RecoveryAvailabilityResult("normal", None)
    since = inputs.settling_since
    assert since is not None
    transition = inputs.last_availability_transition_at
    if transition is not None and transition > since:
        since = transition
    if now - parse_instant(since) >= _SETTLING_LIMIT:
        return RecoveryAvailabilityResult("normal", None)
    return RecoveryAvailabilityResult("recovery_settling", since)
