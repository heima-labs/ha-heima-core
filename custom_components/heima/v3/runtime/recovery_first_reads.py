"""One-time comparison of first fresh reads with checkpoint baselines."""

from ..contracts.payloads import (
    PayloadValidationError,
    PreparedPayload,
    freeze_persisted_projection,
)
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from ..storage.sqlite_recovery_checkpoint import StoredCriticalCheckpointEntries


class RecoveryFirstReads:
    """Keep only baseline membership and affected flags, never current raw values."""

    def __init__(
        self,
        observation_set: RecoveryObservationSet,
        stored: StoredCriticalCheckpointEntries | None,
    ) -> None:
        RecoveryObservationSet.__post_init__(observation_set)
        matched = stored.for_observation_set(observation_set) if stored is not None else None
        self._members = frozenset(observation_set.members)
        self._baselines: dict[RecoveryObservationMember, PreparedPayload] = dict(matched or ())
        self._seen: set[RecoveryObservationMember] = set()
        self._affected: set[RecoveryObservationMember] = set()
        self._unread_baselined_count = len(self._baselines)

    def observe_first_read(
        self,
        member: RecoveryObservationMember,
        available: bool,
        normalized_projection: dict[str, object] | None,
    ) -> None:
        if member not in self._members:
            raise ValueError("First recovery read is outside the pushed set")
        if type(available) is not bool:
            raise TypeError("First recovery read availability must be boolean")
        if member in self._seen:
            return
        self._seen.add(member)
        baseline = self._baselines.get(member)
        if baseline is None:
            return
        self._unread_baselined_count -= 1
        if not available:
            self._affected.add(member)
            return
        if normalized_projection is None:
            return
        try:
            current = freeze_persisted_projection(normalized_projection)
        except PayloadValidationError, TypeError, ValueError:
            return
        if current != baseline:
            self._affected.add(member)

    @property
    def baselined_members(self) -> frozenset[RecoveryObservationMember]:
        return frozenset(self._baselines)

    @property
    def baselined_count(self) -> int:
        return len(self._baselines)

    @property
    def affected_or_unread_count(self) -> int:
        """The power-pattern numerator without rebuilding member sets per cycle."""
        return len(self._affected) + self._unread_baselined_count

    @property
    def unavailable_or_changed_at_first_read(self) -> frozenset[RecoveryObservationMember]:
        # At the 60-second startup boundary, a still-unread member is unavailable.
        return frozenset(self._affected | (self._baselines.keys() - self._seen))
