"""Incremental availability accounting for a pushed recovery observation set."""

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from .recovery_availability import AvailabilityRecoveryState, RecoveryAvailabilityInput


class RecoveryObservationIntake:
    """Accept only fresh member reads; expose O(1) cycle classification inputs."""

    def __init__(
        self, observation_set: RecoveryObservationSet, started_at: EvidenceInstant
    ) -> None:
        RecoveryObservationSet.__post_init__(observation_set)
        parse_instant(started_at)
        self._observation_set = observation_set
        self._members = frozenset(observation_set.members)
        self._started_at = started_at
        self._last_read_at = started_at
        self._availability: dict[RecoveryObservationMember, bool] = {}
        self._unavailable_count = len(observation_set.members)
        self._unread_count = len(observation_set.members)
        self._last_transition_at: EvidenceInstant | None = None

    @property
    def observation_set(self) -> RecoveryObservationSet:
        return self._observation_set

    def read_fresh(
        self, member: RecoveryObservationMember, available: bool, observed_at: EvidenceInstant
    ) -> None:
        if member not in self._members:
            raise ValueError("Recovery intake member is outside the pushed set")
        if type(available) is not bool:
            raise TypeError("Recovery availability must be boolean")
        parse_instant(observed_at)
        if observed_at < self._last_read_at:
            raise ValueError("Recovery member read moves backward")
        previous = self._availability.get(member)
        if previous is None:
            self._unread_count -= 1
        previous_effective = previous if previous is not None else False
        if previous_effective != available:
            self._last_transition_at = observed_at
            self._unavailable_count += -1 if available else 1
        self._availability[member] = available
        self._last_read_at = observed_at

    def cycle_input(
        self,
        observed_at: EvidenceInstant,
        *,
        previous_state: AvailabilityRecoveryState = "startup_recovery",
        settling_since: EvidenceInstant | None = None,
    ) -> RecoveryAvailabilityInput:
        parse_instant(observed_at)
        if observed_at < self._last_read_at:
            raise ValueError("Recovery cycle precedes its member reads")
        return RecoveryAvailabilityInput(
            self._started_at,
            observed_at,
            len(self._observation_set.members),
            self._unread_count,
            self._unavailable_count,
            self._last_transition_at,
            previous_state,
            settling_since,
        )
