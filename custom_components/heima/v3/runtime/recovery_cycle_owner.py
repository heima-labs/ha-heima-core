"""Pre-DAG CA4-151/152 intake and episode composition for a pushed set."""

from collections.abc import Callable
from datetime import timedelta

from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from ..contracts.recovery_view import (
    FrozenRecoveryView,
    RecoveryTargetSnapshot,
    freeze_recovery_view,
)
from ..storage.sqlite_recovery_checkpoint import StoredCriticalCheckpointEntries
from .recovery_episode import RecoveryCycleClassification, RecoveryEpisodeOwner
from .recovery_first_reads import RecoveryFirstReads
from .recovery_observation_intake import RecoveryObservationIntake
from .recovery_power_evidence import assess_power_recovery_counts

_STARTUP_LIMIT = timedelta(seconds=60)


class RecoveryCycleOwner:
    """Keep intake work incremental and classify once at each cycle boundary."""

    def __init__(
        self,
        observation_set: RecoveryObservationSet,
        stored: StoredCriticalCheckpointEntries | None,
        started_at: EvidenceInstant,
        *,
        run_id: str,
    ) -> None:
        RecoveryObservationSet.__post_init__(observation_set)
        parse_instant(started_at)
        self._started_at = started_at
        self._episode = RecoveryEpisodeOwner(started_at, run_id=run_id)
        self._last_cycle_at: EvidenceInstant | None = None
        self._install_set(observation_set, stored)

    def _install_set(
        self,
        observation_set: RecoveryObservationSet,
        stored: StoredCriticalCheckpointEntries | None,
    ) -> None:
        intake = RecoveryObservationIntake(observation_set, self._started_at)
        first_reads = RecoveryFirstReads(observation_set, stored)
        self._intake = intake
        self._first_reads = first_reads
        self._has_power_sensor = any(
            member.kind == "power_evidence" for member in observation_set.members
        )
        self._power_transition_pending = False
        self._pattern_reported = False

    @property
    def observation_set(self) -> RecoveryObservationSet:
        return self._intake.observation_set

    def replace_observation_set(
        self,
        observation_set: RecoveryObservationSet,
        stored: StoredCriticalCheckpointEntries | None,
    ) -> None:
        """Apply one committed generation cutover without reading a live registry."""
        RecoveryObservationSet.__post_init__(observation_set)
        self._install_set(observation_set, stored)

    def read_fresh(
        self,
        member: RecoveryObservationMember,
        available: bool,
        normalized_projection: dict[str, object] | None,
        observed_at: EvidenceInstant,
        *,
        power_off_to_on_during_downtime: bool = False,
    ) -> None:
        if type(power_off_to_on_during_downtime) is not bool:
            raise TypeError("Power transition evidence must be boolean")
        if power_off_to_on_during_downtime and (member.kind != "power_evidence" or not available):
            raise ValueError("Power transition requires an available power-evidence member")
        if self._last_cycle_at is not None and observed_at < self._last_cycle_at:
            raise ValueError("Recovery read precedes the previous cycle")
        self._intake.read_fresh(member, available, observed_at)
        self._first_reads.observe_first_read(member, available, normalized_projection)
        if power_off_to_on_during_downtime:
            self._power_transition_pending = True

    def classify(self, observed_at: EvidenceInstant) -> RecoveryCycleClassification:
        inputs = self._intake.cycle_input(observed_at)
        startup_complete = (
            inputs.unread_count == 0
            or parse_instant(observed_at) - parse_instant(self._started_at) >= _STARTUP_LIMIT
        )
        cause = assess_power_recovery_counts(
            has_declared_sensor=self._has_power_sensor,
            power_off_to_on_during_downtime=self._power_transition_pending,
            baselined_count=self._first_reads.baselined_count,
            affected_count=self._first_reads.affected_or_unread_count,
            after_startup=startup_complete,
        )
        pattern = cause == "baseline_pattern" and not self._pattern_reported
        decision = self._episode.advance(
            inputs, power_evidence=cause == "declared_sensor" or pattern
        )
        self._power_transition_pending = False
        self._pattern_reported |= pattern
        self._last_cycle_at = observed_at
        return decision

    def complete_reconciliation(self, episode_id: str) -> bool:
        return self._episode.complete_reconciliation(episode_id)

    def capture_at_barrier(
        self,
        barrier: CycleInputBarrier,
        eligible_baselines: (
            tuple[RecoveryTargetSnapshot, ...] | Callable[[], tuple[RecoveryTargetSnapshot, ...]]
        ),
    ) -> FrozenRecoveryView:
        """Freeze Recovery once after the cycle's fresh intake is sealed."""
        if type(barrier) is not CycleInputBarrier:
            raise TypeError("Recovery view requires a cycle input barrier")
        barrier.__post_init__()
        decision = self.classify(barrier.when)
        if callable(eligible_baselines):
            baselines = eligible_baselines() if decision.reconciliation_ready else ()
        else:
            baselines = eligible_baselines
        return freeze_recovery_view(decision, baselines)
