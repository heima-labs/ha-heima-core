"""System-owned 60-second checkpoint cadence on the serialized SQLite writer."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from ...contracts.deadlines import Unrepresentable
from ...contracts.instants import EvidenceInstant
from ...contracts.timing import CronEntry, IntervalRecurrence, Window
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.recovery_confirmation import (
    ApprovedRecoveryDispatch,
    RecoveryConfirmationOccurrence,
)
from ...runtime.timing_clock import TimingClock
from ...storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from ...storage.recovery_confirmation_checkpoint_owner import RecoveryConfirmationCheckpointOwner
from ...storage.writer_host import SQLiteWriterHost, WriterAttempt

_CHECKPOINT_ENTRY = CronEntry(
    "recovery_checkpoint",
    "layer0.recovery",
    IntervalRecurrence(Window(60)),
    "Recovery checkpoint",
)


@dataclass(frozen=True, slots=True)
class RecoveryCheckpointRecurrenceFault:
    error_type: str
    message: str


class HARecoveryCheckpointRecurrence:
    """Coalesce periodic ticks; retry a failed exact snapshot before new work."""

    def __init__(
        self,
        recurrences: IntervalRecurrences,
        clock: TimingClock,
        owner: RecoveryCheckpointOwner,
        host: SQLiteWriterHost,
        report: Callable[[RecoveryCheckpointRecurrenceFault], None],
    ) -> None:
        if type(recurrences) is not IntervalRecurrences or type(clock) is not TimingClock:
            raise TypeError("Recovery cadence requires timing owners")
        if type(owner) is not RecoveryCheckpointOwner or type(host) is not SQLiteWriterHost:
            raise TypeError("Recovery cadence requires its checkpoint owner and writer")
        if not callable(report):
            raise TypeError("Recovery cadence requires a diagnostic sink")
        self._recurrences = recurrences
        self._clock = clock
        self._owner = owner
        self._host = host
        self._report = report
        self._task: asyncio.Task[None] | None = None
        self._latest_observed_at: EvidenceInstant | None = None
        self._tick_pending = False
        self._started = False
        self._write_lock = asyncio.Lock()
        self._closing = False
        self._committed_confirmations: dict[
            str, tuple[RecoveryConfirmationOccurrence, ApprovedRecoveryDispatch | None]
        ] = {}

    @property
    def checkpoint(self) -> RecoveryCheckpointOwner:
        return self._owner

    def committed_confirmations(
        self,
    ) -> tuple[tuple[RecoveryConfirmationOccurrence, ApprovedRecoveryDispatch | None], ...]:
        """Return settled transitions awaiting the caller's delivery acknowledgment."""
        return tuple(self._committed_confirmations.values())

    def acknowledge_committed_confirmation(self, operation_id: str) -> bool:
        """Caller invokes after taking responsibility for occurrence and dispatch."""
        return self._committed_confirmations.pop(operation_id, None) is not None

    def _retain_confirmation(
        self,
        occurrence: RecoveryConfirmationOccurrence | None,
        dispatch: ApprovedRecoveryDispatch | None,
    ) -> None:
        if occurrence is None:
            return
        value = (occurrence, dispatch)
        prior = self._committed_confirmations.get(occurrence.operation_id)
        if prior is not None and prior != value:
            raise RuntimeError("Recovery occurrence operation id has conflicting payload")
        self._committed_confirmations[occurrence.operation_id] = value

    def start(self) -> Unrepresentable | None:
        if self._closing:
            raise RuntimeError("Recovery checkpoint cadence is closing")
        if self._started:
            raise RuntimeError("Recovery checkpoint cadence is already installed")
        rejected = self._recurrences.register(_CHECKPOINT_ENTRY, self._on_due)
        if rejected is None:
            self._started = True
        return rejected

    def _on_due(self, _job: object) -> None:
        if self._closing:
            return
        self._latest_observed_at = self._clock.read_execution().cycle_instant
        self._tick_pending = True
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain_ticks())

    async def _drain_ticks(self) -> None:
        while self._tick_pending:
            self._tick_pending = False
            observed_at = self._latest_observed_at
            assert observed_at is not None
            try:
                async with self._write_lock:
                    if self._owner.failed_pending and self._owner.confirmation_pending:
                        raise RuntimeError("Confirmation checkpoint needs its owner retry")
                    attempt = (
                        self._owner.retry()
                        if self._owner.failed_pending
                        else self._owner.dispatch_tick(observed_at)
                    )
                    if attempt is not None:
                        await self._settle(attempt)
            except Exception as error:
                self._report(
                    RecoveryCheckpointRecurrenceFault(type(error).__qualname__, str(error))
                )
                return

    async def _settle(self, attempt: WriterAttempt[bool]) -> None:
        try:
            completion = await self._host.wait(attempt)
        except BaseException:
            completion = await self._host.wait(attempt)
            self._owner.settle(attempt, completion)
            raise
        self._owner.settle(attempt, completion)
        if completion.error is not None:
            raise RuntimeError("Recovery checkpoint write failed") from completion.error

    async def write_immediate_normal(self, observed_at: EvidenceInstant) -> None:
        """Serialize a non-normal to normal snapshot behind an active periodic write."""
        if self._closing:
            raise RuntimeError("Recovery checkpoint cadence is closing")
        async with self._write_lock:
            if self._closing:
                raise RuntimeError("Recovery checkpoint cadence is closing")
            if self._owner.failed_pending and self._owner.confirmation_pending:
                raise RuntimeError("Confirmation checkpoint needs its owner retry")
            if self._owner.failed_pending:
                await self._settle(self._owner.retry())
            await self._settle(self._owner.dispatch_immediate(observed_at))

    async def write_confirmation(
        self, confirmation: RecoveryConfirmationCheckpointOwner
    ) -> tuple[RecoveryConfirmationOccurrence, ApprovedRecoveryDispatch | None]:
        """Serialize a pending request transition with periodic and normal writes."""
        if type(confirmation) is not RecoveryConfirmationCheckpointOwner:
            raise TypeError("Confirmation write needs its matched owner")
        if confirmation.checkpoint is not self._owner:
            raise ValueError("Confirmation write has a different checkpoint owner")
        if self._closing:
            raise RuntimeError("Recovery checkpoint cadence is closing")
        async with self._write_lock:
            if self._closing:
                raise RuntimeError("Recovery checkpoint cadence is closing")
            if self._owner.failed_pending and not self._owner.confirmation_pending:
                await self._settle(self._owner.retry())
            attempt = confirmation.dispatch(retry_failed=self._owner.failed_pending)
            try:
                completion = await self._host.wait(attempt)
            except BaseException:
                completion = await self._host.wait(attempt)
                _, occurrence, dispatch = confirmation.settle(attempt, completion)
                self._retain_confirmation(occurrence, dispatch)
                raise
            _, occurrence, dispatch = confirmation.settle(attempt, completion)
            self._retain_confirmation(occurrence, dispatch)
            if completion.error is not None:
                raise RuntimeError(
                    "Recovery confirmation checkpoint write failed"
                ) from completion.error
            if occurrence is None:
                raise RuntimeError("Recovery confirmation checkpoint lost its occurrence")
            return occurrence, dispatch

    async def wait_idle(self) -> None:
        task = self._task
        if task is not None:
            await asyncio.shield(task)

    async def aclose(self) -> None:
        self._closing = True
        if self._started:
            self._recurrences.cancel(_CHECKPOINT_ENTRY.owner, _CHECKPOINT_ENTRY.job_id)
            self._started = False
        await self.wait_idle()
        async with self._write_lock:
            pass
