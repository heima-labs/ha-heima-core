"""CA4-152 cycle state and pending power episode ownership."""

from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from .recovery_availability import RecoveryAvailabilityInput, assess_recovery_availability

type RecoveryState = Literal[
    "normal", "startup_recovery", "power_recovery", "degraded_recovery", "recovery_settling"
]


@dataclass(frozen=True, slots=True)
class RecoveryCycleClassification:
    state: RecoveryState
    recovery_episode_id: str | None
    reconciliation_ready: bool


class RecoveryEpisodeOwner:
    """Compose O(1) cycle inputs; retain one power episode until evaluation completes."""

    def __init__(self, started_at: EvidenceInstant, *, run_id: str) -> None:
        parse_instant(started_at)
        if type(run_id) is not str or not run_id:
            raise ValueError("Recovery episode needs a nonempty run id")
        canonical_json_bytes(run_id)
        self._started_at = started_at
        self._run_id = run_id
        self._last_cycle: EvidenceInstant | None = None
        self._state: RecoveryState = "startup_recovery"
        self._settling_since: EvidenceInstant | None = None
        self._episode_id: str | None = None
        self._episode_sequence = 0
        self._episode_announced = False
        self._reconciliation_completed = False

    def advance(
        self, inputs: RecoveryAvailabilityInput, *, power_evidence: bool
    ) -> RecoveryCycleClassification:
        inputs.__post_init__()
        if inputs.started_at != self._started_at:
            raise ValueError("Recovery cycle has a different process start")
        if type(power_evidence) is not bool:
            raise TypeError("Power evidence must be boolean")
        if self._last_cycle is not None and inputs.observed_at <= self._last_cycle:
            raise ValueError("Recovery cycle moves backward or repeats")

        episode_id = None if self._reconciliation_completed else self._episode_id
        sequence = self._episode_sequence
        episode_announced = self._episode_announced if episode_id is not None else False
        if power_evidence and episode_id is None:
            sequence += 1
            episode_id = sha256(
                canonical_json_bytes(["layer0.recovery.episode.v1", self._run_id, sequence])
            ).hexdigest()

        prior = "degraded_recovery" if self._state == "power_recovery" else self._state
        availability = assess_recovery_availability(
            replace(inputs, previous_state=prior, settling_since=self._settling_since)
        )
        state: RecoveryState = availability.state
        settling_since = availability.settling_since
        if state == "degraded_recovery" and episode_id is not None:
            episode_announced = True
        elif state not in ("startup_recovery", "degraded_recovery"):
            if episode_id is not None and not episode_announced:
                state = "power_recovery"
                episode_announced = True
                settling_since = None

        self._last_cycle = inputs.observed_at
        self._state = state
        self._settling_since = settling_since
        self._episode_id = episode_id
        self._episode_sequence = sequence
        self._episode_announced = episode_announced
        self._reconciliation_completed = False
        return RecoveryCycleClassification(
            state, episode_id, state == "normal" and episode_id is not None
        )

    def complete_reconciliation(self, episode_id: str) -> bool:
        """Consume an episode only after its full current evaluation completed."""
        if type(episode_id) is not str:
            raise TypeError("Recovery episode id must be text")
        if (
            self._state != "normal"
            or self._episode_id != episode_id
            or self._reconciliation_completed
        ):
            return False
        self._reconciliation_completed = True
        return True
