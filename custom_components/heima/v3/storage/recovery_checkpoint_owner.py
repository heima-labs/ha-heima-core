"""Dirty critical-checkpoint owner with matched worker settlement."""

from collections.abc import Mapping
from datetime import timedelta
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from ..contracts.recovery_view import RecoveryTargetSnapshot
from ..runtime.persistence_health import DurableWriteOutcome
from ..runtime.recovery_confirmation import PendingRecoveryTransition
from ..runtime.recovery_targets import RecoveryChannelIdentity, RecoveryChannelKey
from .sqlite_recovery_checkpoint import (
    PreparedCriticalCheckpointEntries,
    PreparedRecoveryTargets,
    ReplaceCriticalCheckpointEntries,
    prepare_recovery_targets,
)
from .sqlite_recovery_confirmation import WriteRecoveryConfirmationTransition
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


def _compatible_targets(
    source: PreparedRecoveryTargets,
    members: frozenset[RecoveryObservationMember],
    active_channels: Mapping[RecoveryChannelKey, RecoveryChannelIdentity],
) -> PreparedRecoveryTargets:
    retained = tuple(
        entry.snapshot
        for entry in source.entries
        if (
            RecoveryObservationMember(
                f"{entry.snapshot.actuator_id}/{entry.snapshot.controlled_channel}",
                "actuator_channel",
            )
            in members
            and active_channels.get((entry.snapshot.actuator_id, entry.snapshot.controlled_channel))
            == (
                entry.snapshot.actuator_configuration_fingerprint,
                entry.snapshot.policy,
            )
        )
    )
    return prepare_recovery_targets(retained)


class RecoveryCheckpointOwner:
    """Coalesce staged critical entries and retry a failed exact snapshot.

    Layer 2 supplies the observation set; the caller owns source normalization.
    Observations and coalesced targets share one transaction. Confirmation
    records remain a separate future partition.
    """

    def __init__(
        self,
        host: SQLiteWriterHost,
        observation_set: RecoveryObservationSet,
        committed: PreparedCriticalCheckpointEntries | None = None,
        committed_at: EvidenceInstant | None = None,
        committed_targets: PreparedRecoveryTargets | None = None,
    ) -> None:
        if type(host) is not SQLiteWriterHost:
            raise TypeError("Recovery checkpoint owner requires its writer host")
        if type(observation_set) is not RecoveryObservationSet:
            raise TypeError("Recovery checkpoint owner needs the pushed observation set")
        RecoveryObservationSet.__post_init__(observation_set)
        if committed is not None and type(committed) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Committed checkpoint entries must be prepared")
        if committed is not None and committed.observation_set != observation_set:
            raise ValueError("Committed checkpoint has a different observation set")
        if committed is not None and committed_at is None:
            raise ValueError("Committed checkpoint needs its durable instant")
        if committed_at is not None:
            parse_instant(committed_at)
        if committed_targets is not None and committed_at is None:
            raise ValueError("Committed recovery targets need their durable instant")
        if committed_targets is not None:
            PreparedRecoveryTargets.__post_init__(committed_targets)
        empty = PreparedCriticalCheckpointEntries(observation_set, (), observation_set.members)
        empty_targets = prepare_recovery_targets(())
        self._host = host
        self._observation_set = observation_set
        self._committed = committed if committed is not None else empty
        self._committed_at = committed_at
        self._durable_set_unknown = committed_at is not None and committed is None
        self._current = self._committed
        self._committed_targets = (
            committed_targets if committed_targets is not None else empty_targets
        )
        self._current_targets = self._committed_targets
        self._immediate_targets = self._committed_targets
        self._pending: (
            tuple[EvidenceInstant, PreparedCriticalCheckpointEntries, PreparedRecoveryTargets]
            | None
        ) = None
        self._active: WriterAttempt[bool] | None = None
        self._pending_confirmation: PendingRecoveryTransition | None = None

    @property
    def dirty(self) -> bool:
        return (
            self._pending is not None
            or self._durable_set_unknown
            or self._current != self._committed
            or self._current_targets != self._committed_targets
        )

    @property
    def observation_set(self) -> RecoveryObservationSet:
        return self._observation_set

    @property
    def eligible_durable_targets(self) -> tuple[RecoveryTargetSnapshot, ...]:
        """Last settled target snapshot, narrowed by any later generation cutovers."""
        return tuple(entry.snapshot for entry in self._immediate_targets.entries)

    @property
    def failed_pending(self) -> bool:
        return self._pending is not None and self._active is None

    @property
    def confirmation_pending(self) -> bool:
        """Distinguish a confirmation retry from an ordinary checkpoint retry."""
        return self._pending_confirmation is not None

    def stage(self, entries: PreparedCriticalCheckpointEntries) -> None:
        """Memory-only update; multiple changes before a tick coalesce."""
        if type(entries) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Recovery checkpoint needs prepared critical entries")
        PreparedCriticalCheckpointEntries.__post_init__(entries)
        if entries.observation_set != self._observation_set:
            raise ValueError("Checkpoint entries use a different observation set")
        self._current = entries

    def stage_targets(self, snapshots: tuple[RecoveryTargetSnapshot, ...]) -> None:
        """Coalesce accepted target changes for the next 60-second tick."""
        self._current_targets = prepare_recovery_targets(snapshots)

    def replace_observation_set(
        self,
        entries: PreparedCriticalCheckpointEntries,
        active_channels: Mapping[RecoveryChannelKey, RecoveryChannelIdentity],
        *,
        current_targets: tuple[RecoveryTargetSnapshot, ...] | None = None,
    ) -> None:
        """Switch to a committed generation's complete Recovery membership."""
        if type(entries) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Recovery cutover needs prepared critical entries")
        PreparedCriticalCheckpointEntries.__post_init__(entries)
        if not isinstance(active_channels, Mapping):
            raise TypeError("Recovery cutover needs resolved active channels")
        if self._active is not None or self._pending is not None:
            raise RuntimeError("Settle the prior checkpoint before generation cutover")
        source_targets = (
            prepare_recovery_targets(current_targets)
            if current_targets is not None
            else self._current_targets
        )
        members = frozenset(entries.observation_set.members)
        prepared_targets = _compatible_targets(source_targets, members, active_channels)
        immediate_targets = _compatible_targets(self._immediate_targets, members, active_channels)
        self._observation_set = entries.observation_set
        self._current = entries
        self._current_targets = prepared_targets
        self._immediate_targets = immediate_targets

    def dispatch_tick(self, observed_at: EvidenceInstant) -> WriterAttempt[bool] | None:
        parse_instant(observed_at)
        if self._active is not None:
            raise RuntimeError("Recovery checkpoint write is already active")
        if self._pending is not None:
            raise RuntimeError("Retry the failed checkpoint before a new one")
        if not self.dirty:
            return None
        when = observed_at
        if self._committed_at is not None and when <= self._committed_at:
            try:
                when = format_instant(parse_instant(self._committed_at) + timedelta(microseconds=1))
            except (ValueError, OverflowError) as error:
                raise ValueError("Checkpoint instant has no canonical successor") from error
        self._pending = (when, self._current, self._current_targets)
        self._pending_confirmation = None
        return self._submit(retry_failed=False)

    def dispatch_immediate(
        self,
        observed_at: EvidenceInstant,
        confirmation: PendingRecoveryTransition | None = None,
    ) -> WriterAttempt[bool]:
        """Flush current critical observations and a confirmation transition atomically.

        Target changes stay queued for the next periodic tick. A return to normal
        calls this with no confirmation and still forces the critical snapshot.
        """
        parse_instant(observed_at)
        if self._active is not None:
            raise RuntimeError("Recovery checkpoint write is already active")
        if self._pending is not None:
            raise RuntimeError("Retry the failed checkpoint before a new one")
        if confirmation is not None and type(confirmation) is not PendingRecoveryTransition:
            raise TypeError("Immediate confirmation checkpoint needs a typed transition")
        when = observed_at
        if self._committed_at is not None and when <= self._committed_at:
            try:
                when = format_instant(parse_instant(self._committed_at) + timedelta(microseconds=1))
            except (ValueError, OverflowError) as error:
                raise ValueError("Checkpoint instant has no canonical successor") from error
        self._pending = (when, self._current, self._immediate_targets)
        self._pending_confirmation = confirmation
        return self._submit(retry_failed=False)

    def retry(self) -> WriterAttempt[bool]:
        if self._active is not None:
            raise RuntimeError("Recovery checkpoint write is already active")
        if self._pending is None:
            raise RuntimeError("No recovery checkpoint write requires retry")
        return self._submit(retry_failed=True)

    def _submit(self, *, retry_failed: bool) -> WriterAttempt[bool]:
        assert self._pending is not None
        when, entries, targets = self._pending
        operation = ReplaceCriticalCheckpointEntries(when, entries, targets)
        confirmation = (
            WriteRecoveryConfirmationTransition(self._pending_confirmation)
            if self._pending_confirmation is not None
            else None
        )

        def write(connection: Connection) -> TransactionResult[bool]:
            changed = operation(connection)
            if confirmation is not None:
                changed = confirmation(connection) or changed
            return TransactionResult(changed, changed)

        attempt = self._host.dispatch(
            "recovery_checkpoint", write, write_pending=True, retry_failed=retry_failed
        )
        self._active = attempt
        return attempt

    def settle(
        self, attempt: WriterAttempt[bool], completion: WriterCompletion[bool]
    ) -> DurableWriteOutcome | None:
        if attempt is not self._active or self._pending is None:
            raise RuntimeError("Recovery checkpoint attempt is not current")
        outcome = self._host.settle(attempt, completion, retained=completion.error is not None)
        self._active = None
        if completion.error is not None:
            return outcome
        if type(completion.value) is not bool:
            raise RuntimeError("Recovery checkpoint completion has no result")
        when, entries, targets = self._pending
        self._committed = entries
        self._committed_targets = targets
        self._immediate_targets = targets
        self._committed_at = when
        self._durable_set_unknown = False
        self._pending = None
        self._pending_confirmation = None
        return outcome
