"""System-owned 60-second clock comparison and durable gap work."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from ...contracts.deadlines import Unrepresentable
from ...contracts.timing import CronEntry, IntervalRecurrence, Window
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.timing_clock import TimingClock
from ...storage.clock_gap_owner import ClockGapOwner
from ...storage.writer_host import SQLiteWriterHost

_CLOCK_ENTRY = CronEntry(
    "continuity_clock",
    "layer0.continuity",
    IntervalRecurrence(Window(60)),
    "Observation continuity clock",
)


@dataclass(frozen=True, slots=True)
class ClockRecurrenceFault:
    error_type: str
    message: str


class HAClockGapRecurrence:
    """Compare each 60 seconds and settle clock metadata off the HA loop.

    TimingClock's observe port must be this gap owner's `observe`. The same
    owner receives each cycle tick through `Layer01CycleRunner`'s finish port.
    Watermark advancement needs the later complete producer inventory and is
    deliberately not authorized by this clock-only recurrence.
    """

    def __init__(
        self,
        recurrences: IntervalRecurrences,
        clock: TimingClock,
        gaps: ClockGapOwner,
        host: SQLiteWriterHost,
        report: Callable[[ClockRecurrenceFault], None],
    ) -> None:
        if type(recurrences) is not IntervalRecurrences or type(clock) is not TimingClock:
            raise TypeError("Clock recurrence requires timing owners")
        if type(gaps) is not ClockGapOwner or type(host) is not SQLiteWriterHost:
            raise TypeError("Clock recurrence requires its gap owner and worker")
        if not callable(report):
            raise TypeError("Clock recurrence requires a diagnostic sink")
        self._recurrences = recurrences
        self._clock = clock
        self._gaps = gaps
        self._host = host
        self._report = report
        self._task: asyncio.Task[None] | None = None
        self._retry_failed = False
        self._started = False

    def start(self) -> Unrepresentable | None:
        if self._started:
            raise RuntimeError("Clock recurrence is already installed")
        rejected = self._recurrences.register(_CLOCK_ENTRY, self._on_due)
        if rejected is None:
            self._started = True
        return rejected

    def _on_due(self, _job) -> None:
        self._clock.check_periodic()
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain_boundaries())

    async def _drain_boundaries(self) -> None:
        try:
            while True:
                attempt = self._gaps.dispatch(retry_failed=self._retry_failed)
                if attempt is None:
                    self._retry_failed = False
                    return
                completion = await self._host.wait(attempt)
                self._gaps.settle(attempt, completion)
                if completion.error is not None:
                    self._retry_failed = True
                    raise RuntimeError("Clock boundary write failed") from completion.error
                self._retry_failed = False
        except Exception as error:
            self._report(ClockRecurrenceFault(type(error).__qualname__, str(error)))

    async def wait_idle(self) -> None:
        task = self._task
        if task is not None:
            await asyncio.shield(task)

    async def aclose(self) -> None:
        if self._started:
            self._recurrences.cancel(_CLOCK_ENTRY.owner, _CLOCK_ENTRY.job_id)
            self._started = False
        await self.wait_idle()
