"""Dirty critical-checkpoint owner with matched worker settlement."""

from datetime import timedelta
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.recovery_observations import RecoveryObservationSet
from ..runtime.persistence_health import DurableWriteOutcome
from .sqlite_recovery_checkpoint import (
    PreparedCriticalCheckpointEntries,
    ReplaceCriticalCheckpointEntries,
)
from .writer_host import SQLiteWriterHost, TransactionResult, WriterAttempt, WriterCompletion


class RecoveryCheckpointOwner:
    """Coalesce staged critical entries and retry a failed exact snapshot.

    Layer 2 supplies the observation set; the caller owns source normalization. A future
    composed checkpoint will add target and confirmation partitions to the
    same transaction; this owner currently covers only critical entries.
    """

    def __init__(
        self,
        host: SQLiteWriterHost,
        observation_set: RecoveryObservationSet,
        committed: PreparedCriticalCheckpointEntries | None = None,
        committed_at: EvidenceInstant | None = None,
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
        empty = PreparedCriticalCheckpointEntries(observation_set, (), observation_set.members)
        self._host = host
        self._observation_set = observation_set
        self._committed = committed if committed is not None else empty
        self._committed_at = committed_at
        self._durable_set_unknown = committed_at is not None and committed is None
        self._current = self._committed
        self._pending: tuple[EvidenceInstant, PreparedCriticalCheckpointEntries] | None = None
        self._active: WriterAttempt[bool] | None = None

    @property
    def dirty(self) -> bool:
        return (
            self._pending is not None
            or self._durable_set_unknown
            or self._current != self._committed
        )

    @property
    def failed_pending(self) -> bool:
        return self._pending is not None and self._active is None

    def stage(self, entries: PreparedCriticalCheckpointEntries) -> None:
        """Memory-only update; multiple changes before a tick coalesce."""
        if type(entries) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Recovery checkpoint needs prepared critical entries")
        PreparedCriticalCheckpointEntries.__post_init__(entries)
        if entries.observation_set != self._observation_set:
            raise ValueError("Checkpoint entries use a different observation set")
        self._current = entries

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
        self._pending = (when, self._current)
        return self._submit(retry_failed=False)

    def retry(self) -> WriterAttempt[bool]:
        if self._active is not None:
            raise RuntimeError("Recovery checkpoint write is already active")
        if self._pending is None:
            raise RuntimeError("No recovery checkpoint write requires retry")
        return self._submit(retry_failed=True)

    def _submit(self, *, retry_failed: bool) -> WriterAttempt[bool]:
        assert self._pending is not None
        when, entries = self._pending
        operation = ReplaceCriticalCheckpointEntries(when, entries)

        def write(connection: Connection) -> TransactionResult[bool]:
            changed = operation(connection)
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
        when, entries = self._pending
        self._committed = entries
        self._committed_at = when
        self._durable_set_unknown = False
        self._pending = None
        return outcome
