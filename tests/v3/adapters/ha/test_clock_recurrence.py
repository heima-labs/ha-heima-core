"""The system 60-second clock recurrence drains only matched gap boundaries."""

import asyncio
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.clock_recurrence import (
    HAClockGapRecurrence,
    ProducerAccountingState,
    no_active_producer_inventory,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.interval_recurrences import IntervalRecurrences
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from custom_components.heima.v3.storage.clock_gap_owner import ClockGapOwner
from custom_components.heima.v3.storage.continuity_watermark_owner import ContinuityWatermarkOwner
from custom_components.heima.v3.storage.sqlite_clock_gaps import (
    ClockGapBoundaryWrite,
    prepare_clock_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkWrite,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

T0 = EvidenceInstant("2026-10-22T08:00:00.000000+00:00")
T70 = EvidenceInstant("2026-10-22T08:01:10.000000+00:00")
T71 = EvidenceInstant("2026-10-22T08:01:11.000000+00:00")
T131 = EvidenceInstant("2026-10-22T08:02:11.000000+00:00")


def host(path):
    with sqlite3.connect(path, autocommit=True) as connection:
        connection.execute("BEGIN IMMEDIATE")
        prepare_clock_gap_schema(connection)
        prepare_continuity_watermark_schema(connection)
        connection.execute("COMMIT")
    return SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=0))


def durable_watermark(path):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
        ).fetchone()


def complete_producer_inventory(_observed_at):
    return ProducerAccountingState(True, None)


class ClockSource:
    def __init__(self):
        self.wall = T0
        self.monotonic_ns = 0

    def sample(self):
        return ClockSample(self.wall, self.monotonic_ns)


class TimerHandle:
    def __init__(self, seconds, callback):
        self.seconds = seconds
        self.callback = callback
        self.cancelled = False

    def cancel(self):
        self.cancelled = True


class Timer:
    def __init__(self):
        self.handles = []

    def call_later(self, seconds, callback):
        handle = TimerHandle(seconds, callback)
        self.handles.append(handle)
        return handle


def setup(worker, proof=no_active_producer_inventory):
    inventory = AccountingInventory()
    gaps = ClockGapOwner("run", inventory, worker)
    watermark = ContinuityWatermarkOwner(inventory, worker)
    source = ClockSource()
    timer = Timer()
    scheduler = AtJobScheduler(timer)
    clock = TimingClock(CycleClock(), source, scheduler, gaps.observe, lambda _: None)
    recurrence_errors = []
    intervals = IntervalRecurrences(scheduler, clock.read_execution, recurrence_errors.append)
    faults = []
    recurrence = HAClockGapRecurrence(
        intervals, clock, gaps, worker, watermark, proof, faults.append
    )
    clock.next_cycle()
    assert recurrence.start() is None
    assert tuple(entry.job_id for entry in recurrence.entries) == ("continuity_clock",)
    return recurrence, clock, gaps, source, timer, faults, recurrence_errors, inventory


@pytest.mark.asyncio
async def test_periodic_correction_opens_gap_then_next_cycle_ends_it(tmp_path):
    path = tmp_path / "clock.db"
    worker = host(path)
    recurrence, clock, gaps, source, timer, faults, recurrence_errors, _inventory = setup(worker)
    try:
        assert timer.handles[0].seconds == 60
        source.wall, source.monotonic_ns = T70, 60_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert len(gaps.durabilities) == 1
        assert gaps.durabilities[0].gap.end is None
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT boundary FROM clock_gap_boundaries_v1"
            ).fetchall() == [("opening",)]
        source.wall, source.monotonic_ns = T71, 61_000_000_000
        gaps.finish_at_cycle(clock.next_cycle())
        source.wall, source.monotonic_ns = T131, 121_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert gaps.pending_boundaries_acknowledged
        with sqlite3.connect(path) as connection:
            assert {
                row[0] for row in connection.execute("SELECT boundary FROM clock_gap_boundaries_v1")
            } == {"opening", "closing"}
        assert faults == recurrence_errors == []
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_failed_boundary_retries_on_next_tick_without_false_receipt(tmp_path, monkeypatch):
    worker = host(tmp_path / "clock.db")
    recurrence, _clock, gaps, source, timer, faults, _errors, _inventory = setup(worker)
    original = ClockGapBoundaryWrite.__call__
    fail = True

    def fail_once(self, connection):
        nonlocal fail
        if fail:
            fail = False
            raise ValueError("injected")
        return original(self, connection)

    monkeypatch.setattr(ClockGapBoundaryWrite, "__call__", fail_once)
    try:
        source.wall, source.monotonic_ns = T70, 60_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert faults and not gaps.pending_boundaries_acknowledged
        assert gaps.durabilities[0].opening_receipt is None
        source.wall, source.monotonic_ns = T131, 121_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert gaps.durabilities[0].opening_receipt is not None
        assert gaps.durabilities[0].closing_receipt is None
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_overlapping_ticks_do_not_start_a_second_worker(tmp_path, monkeypatch):
    worker = host(tmp_path / "clock.db")
    recurrence, _clock, gaps, source, timer, _faults, _errors, _inventory = setup(worker)
    entered, released = Event(), Event()
    original = ClockGapBoundaryWrite.__call__

    def held(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    monkeypatch.setattr(ClockGapBoundaryWrite, "__call__", held)
    try:
        source.wall, source.monotonic_ns = T70, 60_000_000_000
        timer.handles[-1].callback()
        assert await asyncio.to_thread(entered.wait, 5)
        first_task = recurrence._task
        source.wall, source.monotonic_ns = T131, 121_000_000_000
        timer.handles[-1].callback()
        assert recurrence._task is first_task
        released.set()
        await recurrence.wait_idle()
        assert gaps.durabilities[0].opening_receipt is not None
    finally:
        released.set()
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
@given(count=st.integers(min_value=1, max_value=4))
@settings(max_examples=4, deadline=None)
async def test_generated_ordinary_ticks_keep_one_recurrence_and_no_gap(count):
    with TemporaryDirectory() as directory:
        worker = host(Path(directory) / "clock.db")
        recurrence, _clock, gaps, source, timer, faults, errors, _inventory = setup(worker)
        try:
            for number in range(1, count + 1):
                source.wall = EvidenceInstant(
                    (
                        datetime(2026, 10, 22, 8, tzinfo=UTC) + timedelta(seconds=60 * number)
                    ).isoformat(timespec="microseconds")
                )
                source.monotonic_ns = number * 60_000_000_000
                timer.handles[-1].callback()
                await recurrence.wait_idle()
            assert gaps.durabilities == ()
            assert len(timer.handles) == count + 1
            assert faults == errors == []
        finally:
            await recurrence.aclose()
            await worker.aclose()


@pytest.mark.asyncio
async def test_without_active_producer_inventory_empty_tick_never_certifies_history(tmp_path):
    path = tmp_path / "closed.db"
    worker = host(path)
    recurrence, _clock, _gaps, source, timer, faults, _errors, _inventory = setup(worker)
    try:
        source.wall, source.monotonic_ns = T70, 70_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) is None
        assert faults == []
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_complete_empty_period_advances_only_with_explicit_producer_proof(tmp_path):
    path = tmp_path / "complete.db"
    worker = host(path)
    recurrence, _clock, _gaps, source, timer, faults, _errors, inventory = setup(
        worker, complete_producer_inventory
    )
    try:
        source.wall, source.monotonic_ns = T70, 70_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) == (T70,)
        assert inventory.retired_through == 0
        assert faults == []
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_pending_audit_blocks_watermark_until_matched_sql_receipt(tmp_path):
    path = tmp_path / "audit.db"
    worker = host(path)
    recurrence, _clock, _gaps, source, timer, faults, _errors, inventory = setup(
        worker, complete_producer_inventory
    )
    item = inventory.register("audit")
    resolution = AccountingResolution(item, "written")
    try:
        source.wall, source.monotonic_ns = T70, 70_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) is None

        def write(connection):
            connection.execute("CREATE TABLE accounted_audit (id INTEGER)").close()
            return TransactionResult(AccountedSQLResult((resolution,)), True)

        async with worker.exclusive():
            attempt = inventory.dispatch(worker, "audit", (resolution,), write)
            completion = await worker.wait(attempt)
            assert completion.error is None
            inventory.settle(worker, attempt, completion, retained=False)
        source.wall, source.monotonic_ns = T131, 131_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) == (T131,)
        assert inventory.retired_through == item.sequence
        assert faults == []
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_gap_boundary_is_committed_before_watermark_at_same_tick(tmp_path):
    path = tmp_path / "gap.db"
    worker = host(path)
    recurrence, _clock, gaps, source, timer, faults, _errors, inventory = setup(
        worker, complete_producer_inventory
    )
    try:
        source.wall, source.monotonic_ns = T70, 60_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert gaps.pending_boundaries_acknowledged
        assert durable_watermark(path) == (T70,)
        assert inventory.retired_through == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT boundary FROM clock_gap_boundaries_v1"
            ).fetchall() == [("opening",)]
        assert faults == []
    finally:
        await recurrence.aclose()
        await worker.aclose()


@pytest.mark.asyncio
async def test_failed_watermark_retries_original_instant_before_new_tick(tmp_path, monkeypatch):
    path = tmp_path / "retry.db"
    worker = host(path)
    recurrence, _clock, _gaps, source, timer, faults, _errors, _inventory = setup(
        worker, complete_producer_inventory
    )
    original = ContinuityWatermarkWrite.__call__
    fail = True

    def fail_once(self, connection):
        nonlocal fail
        if fail:
            fail = False
            raise ValueError("injected")
        return original(self, connection)

    monkeypatch.setattr(ContinuityWatermarkWrite, "__call__", fail_once)
    try:
        source.wall, source.monotonic_ns = T70, 70_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) is None
        assert len(faults) == 1
        source.wall, source.monotonic_ns = T131, 131_000_000_000
        timer.handles[-1].callback()
        await recurrence.wait_idle()
        assert durable_watermark(path) == (T70,)
    finally:
        await recurrence.aclose()
        await worker.aclose()
