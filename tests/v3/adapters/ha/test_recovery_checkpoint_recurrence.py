"""60-second Recovery checkpoint cadence uses Timing and the SQLite worker."""

import asyncio
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.recovery_checkpoint_recurrence import (
    HARecoveryCheckpointRecurrence,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.interval_recurrences import IntervalRecurrences
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_critical_checkpoint_entries,
    prepare_recovery_checkpoint_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

T0 = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
MEMBER = RecoveryObservationMember("sensor.power", "sensor")
OBSERVATION_SET = build_recovery_observation_set("generation", (MEMBER,))


class Source:
    def __init__(self):
        self.wall = T0
        self.monotonic_ns = 0

    def sample(self):
        return ClockSample(self.wall, self.monotonic_ns)


class Handle:
    def __init__(self, seconds, callback):
        self.seconds = seconds
        self.callback = callback

    def cancel(self):
        pass


class Timer:
    def __init__(self):
        self.handles = []

    def call_later(self, seconds, callback):
        handle = Handle(seconds, callback)
        self.handles.append(handle)
        return handle


def prepared(value):
    return prepare_critical_checkpoint_entries(OBSERVATION_SET, {MEMBER: {"state": value}})


async def setup(path):
    host = SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=0))

    def schema(connection):
        prepare_recovery_checkpoint_schema(connection)
        return TransactionResult(None, True)

    attempt = host.dispatch("recovery_checkpoint", schema, write_pending=True)
    completion = await host.wait(attempt)
    host.settle(attempt, completion, retained=False)
    assert completion.error is None
    owner = RecoveryCheckpointOwner(host, OBSERVATION_SET)
    source = Source()
    timer = Timer()
    scheduler = AtJobScheduler(timer)
    clock = TimingClock(CycleClock(), source, scheduler, lambda _: None, lambda _: None)
    clock.next_cycle()
    diagnostics = []
    recurrences = IntervalRecurrences(scheduler, clock.read_execution, diagnostics.append)
    faults = []
    cadence = HARecoveryCheckpointRecurrence(recurrences, clock, owner, host, faults.append)
    assert cadence.start() is None
    return cadence, owner, host, source, timer, faults, diagnostics


def durable(path):
    with sqlite3.connect(path) as connection:
        meta = connection.execute("SELECT completed_at FROM recovery_checkpoint_v2").fetchone()
        row = connection.execute(
            "SELECT envelope_bytes FROM recovery_checkpoint_entities_v2"
        ).fetchone()
    return meta, None if row is None else row[0]


def fire(source, timer, seconds):
    source.wall = format_instant(
        datetime(2026, 10, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds)
    )
    source.monotonic_ns = seconds * 1_000_000_000
    timer.handles[-1].callback()


@pytest.mark.asyncio
async def test_clean_tick_avoids_disk_and_dirty_tick_commits(tmp_path):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, source, timer, faults, diagnostics = await setup(path)
    try:
        assert timer.handles[0].seconds == 60
        fire(source, timer, 60)
        await cadence.wait_idle()
        assert durable(path) == (None, None)
        owner.stage(prepared("on"))
        fire(source, timer, 120)
        await cadence.wait_idle()
        meta, row = durable(path)
        assert meta is not None and row is not None and b'"on"' in row
        assert not owner.dirty
        assert faults == diagnostics == []
    finally:
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_tick_retries_original_before_later_stage(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, source, timer, faults, _diagnostics = await setup(path)
    original = ReplaceCriticalCheckpointEntries.__call__
    fail = True

    def fail_once(operation, connection):
        nonlocal fail
        if fail:
            fail = False
            raise OSError("injected")
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", fail_once)
    try:
        owner.stage(prepared("first"))
        fire(source, timer, 60)
        await cadence.wait_idle()
        assert owner.failed_pending and faults and durable(path) == (None, None)
        owner.stage(prepared("second"))
        fire(source, timer, 120)
        await cadence.wait_idle()
        assert b'"first"' in durable(path)[1]
        assert owner.dirty and not owner.failed_pending
        fire(source, timer, 180)
        await cadence.wait_idle()
        assert b'"second"' in durable(path)[1]
        assert not owner.dirty
    finally:
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_overlapping_ticks_share_one_worker_and_write_later_stage(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, source, timer, faults, _diagnostics = await setup(path)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__

    def held(operation, connection):
        entered.set()
        assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held)
    try:
        owner.stage(prepared("first"))
        fire(source, timer, 60)
        assert await asyncio.to_thread(entered.wait, 5)
        first_task = cadence._task
        owner.stage(prepared("second"))
        fire(source, timer, 120)
        assert cadence._task is first_task
        released.set()
        await cadence.wait_idle()
        assert b'"second"' in durable(path)[1]
        assert not owner.dirty and faults == []
    finally:
        released.set()
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=8, deadline=None)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=6), min_size=1, max_size=8))
async def test_generated_pre_tick_updates_coalesce_to_latest_value(values):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "checkpoint.db"
        cadence, owner, host, source, timer, faults, _diagnostics = await setup(path)
        try:
            for value in values:
                owner.stage(prepared(value))
            fire(source, timer, 60)
            await cadence.wait_idle()
            assert durable(path)[1] == prepared(values[-1]).entries[0].envelope_bytes
            assert faults == []
        finally:
            await cadence.aclose()
            await host.aclose()
