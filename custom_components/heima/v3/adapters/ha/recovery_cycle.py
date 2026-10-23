"""HA cycle boundary for A4 Recovery classification and critical checkpointing."""

from ...contracts.cycle_barrier import CycleInputBarrier
from ...contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from ...contracts.recovery_view import FrozenRecoveryView, RecoveryState
from ...runtime.recovery_cycle_owner import RecoveryCycleOwner
from ...storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from ...storage.sqlite_recovery_checkpoint import prepare_critical_checkpoint_entries
from .recovery_checkpoint_recurrence import HARecoveryCheckpointRecurrence


class HARecoveryCycle:
    """Freeze one view after intake; checkpoint a transition to normal immediately."""

    def __init__(
        self,
        cycle: RecoveryCycleOwner,
        checkpoint: RecoveryCheckpointOwner,
        cadence: HARecoveryCheckpointRecurrence,
    ) -> None:
        if type(cycle) is not RecoveryCycleOwner:
            raise TypeError("Recovery cycle boundary needs its classification owner")
        if type(checkpoint) is not RecoveryCheckpointOwner:
            raise TypeError("Recovery cycle boundary needs its checkpoint owner")
        if type(cadence) is not HARecoveryCheckpointRecurrence:
            raise TypeError("Recovery cycle boundary needs its HA checkpoint cadence")
        if cycle.observation_set != checkpoint.observation_set:
            raise ValueError("Recovery cycle and checkpoint have different sets")
        if cadence.checkpoint is not checkpoint:
            raise ValueError("Recovery cycle cadence has a different checkpoint owner")
        self._cycle = cycle
        self._checkpoint = checkpoint
        self._cadence = cadence
        self._previous_state: RecoveryState = "startup_recovery"
        self._normal_checkpoint_due = False
        self._last_view: FrozenRecoveryView | None = None
        self._last_view_set: RecoveryObservationSet | None = None

    async def capture_after_intake(
        self,
        barrier: CycleInputBarrier,
        projections: dict[RecoveryObservationMember, dict[str, object]],
    ) -> FrozenRecoveryView:
        """Stage bounded projections and freeze only settled, cutover-safe targets."""
        if self._cycle.observation_set != self._checkpoint.observation_set:
            raise RuntimeError("Recovery generation changed outside the between-cycle cutover")
        entries = prepare_critical_checkpoint_entries(self._cycle.observation_set, projections)
        self._checkpoint.stage(entries)
        view = self._cycle.capture_at_barrier(
            barrier, lambda: self._checkpoint.eligible_durable_targets
        )
        self._last_view = view
        self._last_view_set = self._cycle.observation_set
        if self._previous_state != "normal" and view.state == "normal":
            self._normal_checkpoint_due = True
        self._previous_state = view.state
        if self._normal_checkpoint_due:
            await self._cadence.write_immediate_normal(barrier.when)
            self._normal_checkpoint_due = False
        return view

    def complete_reconciliation(self, view: FrozenRecoveryView) -> bool:
        """Caller invokes only after this view's complete current evaluation commits."""
        if type(view) is not FrozenRecoveryView:
            raise TypeError("Recovery completion requires its frozen cycle view")
        view.__post_init__()
        if view is not self._last_view:
            raise RuntimeError("Recovery completion requires the latest cycle view")
        if (
            self._cycle.observation_set != self._last_view_set
            or self._checkpoint.observation_set != self._last_view_set
        ):
            raise RuntimeError("Recovery generation changed after the cycle view")
        return view.recovery_episode_id is not None and self._cycle.complete_reconciliation(
            view.recovery_episode_id
        )
