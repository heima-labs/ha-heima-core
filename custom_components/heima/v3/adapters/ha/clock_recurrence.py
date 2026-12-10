"""System-owned 60-second clock comparison and durable gap work."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass

from ...contracts.deadlines import Unrepresentable
from ...contracts.instants import EvidenceInstant, parse_instant
from ...contracts.timing import CronEntry, IntervalRecurrence, Window
from ...runtime.interval_recurrences import IntervalRecurrences
from ...runtime.timing_clock import TimingClock
from ...storage.clock_gap_owner import ClockGapOwner
from ...storage.continuity_watermark_owner import ContinuityWatermarkOwner
from ...storage.sqlite_continuity_watermark import ContinuityWatermarkResult
from ...storage.writer_host import SQLiteWriterHost, WriterAttempt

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


@dataclass(frozen=True, slots=True)
class ProducerAccountingState:
    """Coordinator claim; only a validated active producer owner may assert true."""

    inventory_complete: bool
    producer_blocked_at: EvidenceInstant | None

    def __post_init__(self) -> None:
        if self.producer_blocked_at is not None:
            parse_instant(self.producer_blocked_at)


def no_active_producer_inventory(
    _observed_at: EvidenceInstant,
) -> ProducerAccountingState:
    """Fail closed until B1/C3/D1 supplies an active complete owner."""
    return ProducerAccountingState(False, None)


class HAClockGapRecurrence:
    """Compare each 60 seconds and settle clock metadata off the HA loop.

    TimingClock's observe port must be this gap owner's `observe`. The same
    owner receives each cycle tick through `Layer01CycleRunner`'s finish port.
    Watermark advancement requires the later complete producer inventory; the
    clock recurrence itself supplies no such proof.
    """

    def __init__(
        self,
        recurrences: IntervalRecurrences,
        clock: TimingClock,
        gaps: ClockGapOwner,
        host: SQLiteWriterHost,
        watermark: ContinuityWatermarkOwner,
        read_producer_accounting: Callable[[EvidenceInstant], ProducerAccountingState],
        report: Callable[[ClockRecurrenceFault], None],
        write_lock: asyncio.Lock | None = None,
        on_tick: Callable[[], None] | None = None,
    ) -> None:
        self._recurrences = recurrences
        self._clock = clock
        self._gaps = gaps
        self._host = host
        self._watermark = watermark
        self._read_producer_accounting = read_producer_accounting
        self._report = report
        self._write_lock = write_lock
        self._on_tick = on_tick
        self._task: asyncio.Task[None] | None = None
        self._retry_failed = False
        self._watermark_failed = False
        self._tick_pending = False
        self._started = False

    @property
    def entries(self) -> tuple[CronEntry, ...]:
        return self._recurrences.entries

    def start(self) -> Unrepresentable | None:
        if self._started:
            raise RuntimeError("Clock recurrence is already installed")
        rejected = self._recurrences.register(_CLOCK_ENTRY, self._on_due)
        if rejected is None:
            self._started = True
        return rejected

    def _on_due(self, _job) -> None:
        if self._on_tick is not None:
            self._on_tick()
        self._tick_pending = True
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain_ticks())

    async def _drain_ticks(self) -> None:
        while self._tick_pending:
            self._tick_pending = False
            try:
                await self._compare_and_drain()
            except Exception as error:  # noqa: BLE001 - report and keep recurrence alive
                self._report(ClockRecurrenceFault(type(error).__qualname__, str(error)))

    async def _compare_and_drain(self) -> None:
        comparison = self._clock.check_periodic()
        assert comparison.execution_clock is not None
        await self._drain_one_tick(comparison.execution_clock.cycle_instant)

    async def _drain_one_tick(self, observed_at: EvidenceInstant) -> None:
        async with self._host.exclusive():
            while True:
                if self._write_lock is None:
                    attempt = self._gaps.dispatch(retry_failed=self._retry_failed)
                else:
                    async with self._write_lock:
                        attempt = self._gaps.dispatch(retry_failed=self._retry_failed)
                if attempt is None:
                    if self._write_lock is None:
                        self._retry_failed = False
                    else:
                        async with self._write_lock:
                            self._retry_failed = False
                    break
                try:
                    gap_completion = await self._host.wait(attempt)
                except BaseException:
                    gap_completion = await self._host.wait(attempt)
                    if self._write_lock is None:
                        self._settle_gap(attempt, gap_completion)
                    else:
                        async with self._write_lock:
                            self._settle_gap(attempt, gap_completion)
                    raise
                if self._write_lock is None:
                    self._settle_gap(attempt, gap_completion)
                else:
                    async with self._write_lock:
                        self._settle_gap(attempt, gap_completion)
                if gap_completion.error is not None:
                    raise RuntimeError("Clock boundary write failed") from gap_completion.error
            watermark_attempt: WriterAttempt[ContinuityWatermarkResult] | None
            if self._write_lock is None:
                watermark_attempt = self._dispatch_watermark(observed_at)
            else:
                async with self._write_lock:
                    watermark_attempt = self._dispatch_watermark(observed_at)
            if watermark_attempt is not None:
                try:
                    watermark_completion = await self._host.wait(watermark_attempt)
                except BaseException:
                    watermark_completion = await self._host.wait(watermark_attempt)
                    if self._write_lock is None:
                        self._settle_watermark(watermark_attempt, watermark_completion)
                    else:
                        async with self._write_lock:
                            self._settle_watermark(watermark_attempt, watermark_completion)
                    raise
                if self._write_lock is None:
                    self._settle_watermark(watermark_attempt, watermark_completion)
                else:
                    async with self._write_lock:
                        self._settle_watermark(watermark_attempt, watermark_completion)
                if watermark_completion.error is not None:
                    raise RuntimeError(
                        "Continuity watermark write failed"
                    ) from watermark_completion.error

    def _settle_gap(self, attempt, completion) -> None:
        self._gaps.settle(attempt, completion)
        self._retry_failed = completion.error is not None

    def _dispatch_watermark(
        self, observed_at: EvidenceInstant
    ) -> WriterAttempt[ContinuityWatermarkResult] | None:
        if self._watermark_failed:
            return self._watermark.retry()
        proof = self._read_producer_accounting(observed_at)
        ProducerAccountingState.__post_init__(proof)
        return self._watermark.dispatch(
            observed_at,
            inventory_complete=proof.inventory_complete,
            producer_blocked_at=proof.producer_blocked_at,
        )

    def _settle_watermark(
        self, attempt: WriterAttempt[ContinuityWatermarkResult], completion
    ) -> None:
        self._watermark.settle(attempt, completion)
        self._watermark_failed = completion.error is not None

    async def wait_idle(self) -> None:
        task = self._task
        if task is not None:
            await asyncio.shield(task)

    async def aclose(self) -> None:
        if self._started:
            self._recurrences.cancel(_CLOCK_ENTRY.owner, _CLOCK_ENTRY.job_id)
            self._started = False
        await self.wait_idle()
