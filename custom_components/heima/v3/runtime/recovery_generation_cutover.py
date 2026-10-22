"""Between-cycle A4 handoff of one committed C1 Recovery generation."""

from ..storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from ..storage.sqlite_recovery_checkpoint import (
    PreparedCriticalCheckpointEntries,
    StoredCriticalCheckpointEntries,
)
from .recovery_cycle_owner import RecoveryCycleOwner
from .recovery_generation_handoff import RecoveryGenerationHandoff
from .recovery_targets import RecoveryTargets


class RecoveryGenerationCutover:
    """Push one validated set to intake, targets and checkpoint after commit."""

    def __init__(
        self,
        cycle: RecoveryCycleOwner,
        targets: RecoveryTargets,
        checkpoint: RecoveryCheckpointOwner,
    ) -> None:
        if type(cycle) is not RecoveryCycleOwner:
            raise TypeError("Recovery cutover needs its cycle owner")
        if type(targets) is not RecoveryTargets:
            raise TypeError("Recovery cutover needs its target owner")
        if type(checkpoint) is not RecoveryCheckpointOwner:
            raise TypeError("Recovery cutover needs its checkpoint owner")
        self._cycle = cycle
        self._targets = targets
        self._checkpoint = checkpoint

    def apply(
        self,
        handoff: RecoveryGenerationHandoff,
        entries: PreparedCriticalCheckpointEntries,
        stored: StoredCriticalCheckpointEntries | None,
    ) -> None:
        """Caller invokes only at a committed manifest cutover between cycles."""
        if type(handoff) is not RecoveryGenerationHandoff:
            raise TypeError("Recovery cutover needs the resolved C1 handoff")
        handoff.__post_init__()
        if type(entries) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Recovery cutover needs prepared critical entries")
        entries.__post_init__()
        if entries.observation_set != handoff.observation_set:
            raise ValueError("Recovery cutover entries differ from the C1 set")
        if self._cycle.observation_set != self._checkpoint.observation_set:
            raise RuntimeError("Recovery owners disagree on active membership")
        if stored is not None:
            if type(stored) is not StoredCriticalCheckpointEntries:
                raise TypeError("Recovery cutover baseline needs stored checkpoint entries")
            stored.for_observation_set(handoff.observation_set)
        active_channels = dict(handoff.active_channels)
        self._checkpoint.replace_observation_set(
            entries,
            active_channels,
            current_targets=self._targets.snapshot(),
        )
        self._targets.retain_compatible(active_channels)
        self._cycle.replace_observation_set(handoff.observation_set, stored)
