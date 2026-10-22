"""System-owned 60-second checkpoint cadence on the serialized SQLite writer."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from ...contracts.deadlines import Unrepresentable
from ...contracts.instants import EvidenceInstant
from ...contracts.timing import CronEntry, IntervalRecurrence, Window
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.timing_clock import TimingClock
from ...storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from ...storage.writer_host import SQLiteWriterHost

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

    def start(self) -> Unrepresentable | None:
        if self._started:
            raise RuntimeError("Recovery checkpoint cadence is already installed")
        rejected = self._recurrences.register(_CHECKPOINT_ENTRY, self._on_due)
        if rejected is None:
            self._started = True
        return rejected

    def _on_due(self, _job: object) -> None:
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
                attempt = (
                    self._owner.retry()
                    if self._owner.failed_pending
                    else self._owner.dispatch_tick(observed_at)
                )
                if attempt is None:
                    continue
                completion = await self._host.wait(attempt)
                self._owner.settle(attempt, completion)
                if completion.error is not None:
                    raise RuntimeError("Recovery checkpoint write failed") from completion.error
            except Exception as error:
                self._report(
                    RecoveryCheckpointRecurrenceFault(type(error).__qualname__, str(error))
                )
                return

    async def wait_idle(self) -> None:
        task = self._task
        if task is not None:
            await asyncio.shield(task)

    async def aclose(self) -> None:
        if self._started:
            self._recurrences.cancel(_CHECKPOINT_ENTRY.owner, _CHECKPOINT_ENTRY.job_id)
            self._started = False
        await self.wait_idle()
