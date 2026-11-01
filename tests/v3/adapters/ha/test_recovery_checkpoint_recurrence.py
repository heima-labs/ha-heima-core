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
from custom_components.heima.v3.runtime.recovery_confirmation import RecoveryConfirmationOwner
from custom_components.heima.v3.runtime.response_ingress import ResponseIngress
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.recovery_confirmation_checkpoint_owner import (
    RecoveryConfirmationCheckpointOwner,
)
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_critical_checkpoint_entries,
    prepare_recovery_checkpoint_schema,
)
from custom_components.heima.v3.storage.sqlite_recovery_confirmation import (
    WriteRecoveryConfirmationTransition,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult
from tests.v3.adapters.ha import test_clock_recurrence as clock_test
from tests.v3.storage.test_recovery_confirmation_checkpoint_owner import proposal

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

    async with host.exclusive():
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
async def test_recovery_checkpoint_and_clock_write_concurrently(tmp_path, monkeypatch):
    path = tmp_path / "shared-writer.db"
    cadence, owner, host, source, timer, faults, _ = await setup(path)
    with sqlite3.connect(path, autocommit=True) as connection:
        connection.execute("BEGIN IMMEDIATE")
        clock_test.prepare_clock_gap_schema(connection)
        clock_test.prepare_continuity_watermark_schema(connection)
        connection.execute("COMMIT")
    clock, _, gaps, clock_source, clock_timer, clock_faults, _, _ = clock_test.setup(host)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__

    def held(operation, connection):
        entered.set()
        assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held)
    try:
        owner.stage(prepared("on"))
        fire(source, timer, 60)
        assert await asyncio.to_thread(entered.wait, 5)
        clock_source.wall, clock_source.monotonic_ns = clock_test.T70, 60_000_000_000
        clock_timer.handles[-1].callback()
        released.set()
        await cadence.wait_idle()
        await clock.wait_idle()
        assert durable(path)[0] is not None
        assert gaps.durabilities[0].opening_receipt is not None
        assert faults == clock_faults == []
    finally:
        released.set()
        await cadence.aclose()
        await clock.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_cancelled_checkpoint_owner_releases_next_writer(tmp_path, monkeypatch):
    path = tmp_path / "cancelled-writer.db"
    cadence, owner, host, _source, _timer, _faults, _ = await setup(path)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__

    def held(operation, connection):
        entered.set()
        assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held)
    try:
        owner.stage(prepared("on"))
        first = asyncio.create_task(cadence.write_immediate_normal(T0))
        assert await asyncio.to_thread(entered.wait, 5)
        first.cancel()
        released.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        async with host.exclusive():
            attempt = host.dispatch(
                "recovery_checkpoint",
                lambda _: TransactionResult("next", False),
                write_pending=False,
            )
            completion = await host.wait(attempt)
            host.settle(attempt, completion, retained=False)
        assert completion.value == "next"
        assert host.active is None
    finally:
        released.set()
        await cadence.aclose()
        await host.aclose()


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
async def test_immediate_normal_waits_for_active_tick_and_commits_latest_observation(
    tmp_path, monkeypatch
):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, source, timer, faults, _diagnostics = await setup(path)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__
    count = 0

    def held_first(operation, connection):
        nonlocal count
        count += 1
        if count == 1:
            entered.set()
            assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held_first)
    try:
        owner.stage(prepared("first"))
        fire(source, timer, 60)
        assert await asyncio.to_thread(entered.wait, 5)
        owner.stage(prepared("latest"))
        immediate = asyncio.create_task(
            cadence.write_immediate_normal(
                format_instant(datetime(2026, 10, 22, 12, 1, 1, tzinfo=UTC))
            )
        )
        await asyncio.sleep(0)
        assert not immediate.done()
        released.set()
        await immediate
        await cadence.wait_idle()
        assert b'"latest"' in durable(path)[1]
        assert count == 2 and faults == []
    finally:
        released.set()
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_confirmation_waits_for_tick_and_is_published_only_after_commit(
    tmp_path, monkeypatch
):
    path = tmp_path / "checkpoint.db"
    cadence, checkpoint, host, source, timer, faults, _diagnostics = await setup(path)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__

    def held_first(operation, connection):
        if not entered.is_set():
            entered.set()
            assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held_first)
    owner = RecoveryConfirmationOwner(run_id="run-a")
    ingress = ResponseIngress(lambda _: None)
    confirmation = RecoveryConfirmationCheckpointOwner(checkpoint, owner, ingress)
    try:
        checkpoint.stage(prepared("first"))
        fire(source, timer, 60)
        assert await asyncio.to_thread(entered.wait, 5)
        pending = owner.begin_outcome(
            proposal(), generation_fingerprint="generation-a", now=T0, monotonic_ns=0
        )
        assert pending is not None
        write = asyncio.create_task(cadence.write_confirmation(confirmation))
        await asyncio.sleep(0)
        assert not write.done() and owner.open_requests() == ()
        released.set()
        occurrence, dispatch = await write
        assert occurrence.phase == "opened" and dispatch is None
        assert cadence.committed_confirmations() == ((occurrence, dispatch),)
        assert owner.open_requests()[0].request_id == pending.request.request_id
        assert faults == []
    finally:
        released.set()
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_cancelled_confirmation_wait_retains_committed_occurrence(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, checkpoint, host, _source, _timer, _faults, _diagnostics = await setup(path)
    entered, released = Event(), Event()
    original = WriteRecoveryConfirmationTransition.__call__

    def held(operation, connection):
        entered.set()
        assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(WriteRecoveryConfirmationTransition, "__call__", held)
    owner = RecoveryConfirmationOwner(run_id="run-a")
    confirmation = RecoveryConfirmationCheckpointOwner(
        checkpoint, owner, ResponseIngress(lambda _: None)
    )
    pending = owner.begin_outcome(
        proposal(), generation_fingerprint="generation-a", now=T0, monotonic_ns=0
    )
    assert pending is not None
    try:
        write = asyncio.create_task(cadence.write_confirmation(confirmation))
        assert await asyncio.to_thread(entered.wait, 5)
        write.cancel()
        released.set()
        with pytest.raises(asyncio.CancelledError):
            await write
        retained = cadence.committed_confirmations()
        assert len(retained) == 1
        occurrence, dispatch = retained[0]
        assert occurrence.phase == "opened" and dispatch is None
        assert occurrence.request_id == pending.request.request_id
        assert owner.open_requests()[0].request_id == pending.request.request_id
        assert cadence.acknowledge_committed_confirmation(occurrence.operation_id)
        assert not cadence.acknowledge_committed_confirmation(occurrence.operation_id)
        assert cadence.committed_confirmations() == ()
    finally:
        released.set()
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_confirmation_is_retried_only_by_confirmation_owner(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, checkpoint, host, source, timer, faults, _diagnostics = await setup(path)
    owner = RecoveryConfirmationOwner(run_id="run-a")
    confirmation = RecoveryConfirmationCheckpointOwner(
        checkpoint, owner, ResponseIngress(lambda _: None)
    )
    pending = owner.begin_outcome(
        proposal(), generation_fingerprint="generation-a", now=T0, monotonic_ns=0
    )
    assert pending is not None
    original = WriteRecoveryConfirmationTransition.__call__
    fail = True

    def fail_once(operation, connection):
        nonlocal fail
        if fail:
            fail = False
            raise OSError("injected")
        return original(operation, connection)

    monkeypatch.setattr(WriteRecoveryConfirmationTransition, "__call__", fail_once)
    try:
        with pytest.raises(RuntimeError, match="confirmation checkpoint write failed"):
            await cadence.write_confirmation(confirmation)
        assert cadence.committed_confirmations() == ()
        assert checkpoint.failed_pending and checkpoint.confirmation_pending
        fire(source, timer, 60)
        await cadence.wait_idle()
        assert faults and checkpoint.failed_pending and owner.open_requests() == ()
        with pytest.raises(RuntimeError, match="needs its owner retry"):
            await cadence.write_immediate_normal(T0)
        occurrence, dispatch = await cadence.write_confirmation(confirmation)
        assert occurrence.phase == "opened" and dispatch is None
        assert cadence.committed_confirmations() == ((occurrence, dispatch),)
        assert owner.open_requests()[0].request_id == pending.request.request_id
    finally:
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_immediate_normal_retries_failed_periodic_snapshot_first(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, source, timer, faults, _diagnostics = await setup(path)
    original = ReplaceCriticalCheckpointEntries.__call__
    writes = []
    fail = True

    def fail_first(operation, connection):
        nonlocal fail
        writes.append(operation.prepared.entries[0].envelope_bytes)
        if fail:
            fail = False
            raise OSError("injected")
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", fail_first)
    try:
        owner.stage(prepared("prior"))
        fire(source, timer, 60)
        await cadence.wait_idle()
        assert owner.failed_pending and faults
        owner.stage(prepared("normal"))
        await cadence.write_immediate_normal(T0)
        assert len(writes) == 3
        assert writes[0] == writes[1] == prepared("prior").entries[0].envelope_bytes
        assert writes[2] == prepared("normal").entries[0].envelope_bytes
        assert b'"normal"' in durable(path)[1]
    finally:
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
async def test_close_drains_active_immediate_write_before_writer_shutdown(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    cadence, owner, host, _source, _timer, _faults, _diagnostics = await setup(path)
    entered, released = Event(), Event()
    original = ReplaceCriticalCheckpointEntries.__call__

    def held(operation, connection):
        entered.set()
        assert released.wait(5)
        return original(operation, connection)

    monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", held)
    try:
        owner.stage(prepared("normal"))
        immediate = asyncio.create_task(cadence.write_immediate_normal(T0))
        assert await asyncio.to_thread(entered.wait, 5)
        closing = asyncio.create_task(cadence.aclose())
        await asyncio.sleep(0)
        assert not closing.done()
        released.set()
        await immediate
        await closing
        assert b'"normal"' in durable(path)[1]
        with pytest.raises(RuntimeError, match="closing"):
            await cadence.write_immediate_normal(T0)
    finally:
        released.set()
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
