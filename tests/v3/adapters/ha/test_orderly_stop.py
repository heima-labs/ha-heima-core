"""A4 HA shutdown ordering, accounting and matched SQLite receipts."""

import asyncio
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.clock_recurrence import (
    ProducerAccountingState,
    no_active_producer_inventory,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from custom_components.heima.v3.storage.sqlite_clean_shutdown import RecordCleanCycleMarker
from custom_components.heima.v3.storage.sqlite_cycle_batch import CycleFactBatchWrite
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    CloseProcessInterruption,
    RecordOrderlyObservationStop,
)
from custom_components.heima.v3.storage.writer_host import TransactionResult
from tests.v3.storage.test_sqlite_process_interruption import intake
from tests.v3.support.continuity_accounting import instant


async def opened_and_closed(path):
    runtime = await start_ha_runtime(path)
    gate, host = runtime._gate, runtime._host
    await runtime.close_interruption(intake(1, 8))
    return runtime, gate, host


async def committed_empty_cycle(host):
    marker = CycleCommitMarker(1, instant(8))
    operation = CycleFactBatchWrite("run-one", marker, ())
    async with host.exclusive():
        attempt = host.dispatch(
            "facts",
            lambda connection: TransactionResult(operation(connection), True),
            write_pending=True,
        )
        completion = await host.wait(attempt)
        assert completion.error is None
        host.settle(attempt, completion, retained=False)
    return marker


def complete(_observed_at):
    return ProducerAccountingState(True, None)


def disk_rows(path):
    with sqlite3.connect(path) as connection:
        return (
            tuple(connection.execute("SELECT stopped_at FROM orderly_observation_stops_v1")),
            tuple(connection.execute("SELECT cycle_id FROM clean_shutdown_markers_v1")),
        )


def stop_owner(runtime, inventory, events, *, proof=complete, last=lambda: None):
    async def quiesce():
        events.append("quiesce")

    async def clock():
        events.append("clock")

    async def recovery():
        events.append("recovery")

    async def drain():
        events.append("drain")

    return runtime.orderly_stop(
        inventory,
        PreviousCycleOwner(()),
        quiesce_intake=quiesce,
        stop_clock_recurrence=clock,
        stop_recovery_checkpoint_recurrence=recovery,
        drain_accepted=drain,
        read_producer_accounting=proof,
        read_last_clean_cycle=last,
    )


@pytest.mark.asyncio
async def test_orderly_stop_quiesces_before_freezing_and_writes_after_drain(tmp_path):
    path = tmp_path / "stop.db"
    runtime, gate, host = await opened_and_closed(path)
    marker = await committed_empty_cycle(host)
    inventory, events = AccountingInventory(), []
    owner = stop_owner(runtime, inventory, events, last=lambda: (marker, "generation-one"))
    try:
        await owner.begin("run-one", instant(9))
        assert events == ["quiesce", "clock", "recovery"]
        with pytest.raises(RuntimeError, match="frozen"):
            inventory.register("fact")
        assert await owner.finish()
        assert events == ["quiesce", "clock", "recovery", "drain"]
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ((1,),))
        with pytest.raises(RuntimeError, match="complete"):
            await owner.finish()
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "proof",
    [
        no_active_producer_inventory,
        lambda _observed_at: ProducerAccountingState(True, instant(8)),
    ],
)
async def test_unavailable_producer_inventory_never_records_orderly_stop(tmp_path, proof):
    path = tmp_path / "blocked.db"
    runtime, gate, host = await opened_and_closed(path)
    owner = stop_owner(runtime, AccountingInventory(), [], proof=proof)
    try:
        await owner.begin("run-one", instant(9))
        with pytest.raises(RuntimeError, match="not complete|blocked producer"):
            await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == ((), ())
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_pending_audit_must_be_settled_before_stop(tmp_path):
    path = tmp_path / "audit.db"
    runtime, gate, host = await opened_and_closed(path)
    inventory = AccountingInventory()
    item = inventory.register("audit")
    owner = stop_owner(runtime, inventory, [])
    try:
        await owner.begin("run-one", instant(9))
        with pytest.raises(RuntimeError, match="pending"):
            await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == ((), ())
        resolution = AccountingResolution(item, "written")

        def write(connection):
            connection.execute("CREATE TABLE settled_audit (id INTEGER)").close()
            return TransactionResult(AccountedSQLResult((resolution,)), True)

        async with host.exclusive():
            attempt = inventory.dispatch(host, "audit", (resolution,), write)
            completion = await host.wait(attempt)
            inventory.settle(host, attempt, completion, retained=False)
        assert not await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ())
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_failed_stop_retries_same_final_barrier(tmp_path, monkeypatch):
    path = tmp_path / "stop-retry.db"
    runtime, gate, host = await opened_and_closed(path)
    owner = stop_owner(runtime, AccountingInventory(), [])
    original = RecordOrderlyObservationStop.__call__
    fail = True

    def fail_once(self, connection):
        nonlocal fail
        if fail:
            fail = False
            raise ValueError("injected stop failure")
        return original(self, connection)

    monkeypatch.setattr(RecordOrderlyObservationStop, "__call__", fail_once)
    try:
        await owner.begin("run-one", instant(9))
        with pytest.raises(RuntimeError, match="observation stop failed"):
            await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == ((), ())
        assert not await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ())
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_failed_clean_marker_retries_after_durable_stop(tmp_path, monkeypatch):
    path = tmp_path / "marker-retry.db"
    runtime, gate, host = await opened_and_closed(path)
    marker = await committed_empty_cycle(host)
    owner = stop_owner(runtime, AccountingInventory(), [], last=lambda: (marker, "generation-one"))
    original = RecordCleanCycleMarker.__call__
    fail = True

    def fail_once(self, connection):
        nonlocal fail
        if fail:
            fail = False
            raise ValueError("injected marker failure")
        return original(self, connection)

    monkeypatch.setattr(RecordCleanCycleMarker, "__call__", fail_once)
    try:
        await owner.begin("run-one", instant(9))
        with pytest.raises(RuntimeError, match="Clean shutdown marker failed"):
            await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ())
        assert await owner.finish()
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ((1,),))
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_wait_settles_exact_stop_before_retry(tmp_path, monkeypatch):
    path = tmp_path / "cancel.db"
    runtime, gate, host = await opened_and_closed(path)
    owner = stop_owner(runtime, AccountingInventory(), [])
    entered, released = Event(), Event()
    original = RecordOrderlyObservationStop.__call__

    def held(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    monkeypatch.setattr(RecordOrderlyObservationStop, "__call__", held)
    try:
        await owner.begin("run-one", instant(9))
        task = asyncio.create_task(owner.finish())
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        released.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ())
        assert not await owner.finish()
    finally:
        released.set()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_ha_closure_retry_keeps_original_complete_intake(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "close-retry.db")
    original = CloseProcessInterruption.__call__
    fail = True

    def fail_once(self, connection):
        nonlocal fail
        if fail:
            fail = False
            raise ValueError("injected closure failure")
        return original(self, connection)

    monkeypatch.setattr(CloseProcessInterruption, "__call__", fail_once)
    first = intake(1, 8)
    try:
        with pytest.raises(RuntimeError, match="closure failed"):
            await runtime.close_interruption(first)
        with pytest.raises(RuntimeError, match="changed its intake barrier"):
            await runtime.close_interruption(intake(2, 9))
        await runtime.close_interruption(first)
        assert runtime._gate.require_durable_closure().closed_at == instant(8)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
@given(count=st.integers(min_value=0, max_value=4))
@settings(max_examples=5, deadline=None)
async def test_generated_audit_prefix_requires_every_matched_receipt(count):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "audit-prefix.db"
        runtime, gate, host = await opened_and_closed(path)
        inventory = AccountingInventory()
        items = tuple(inventory.register("audit") for _ in range(count))
        owner = stop_owner(runtime, inventory, [])
        try:
            await owner.begin("run-one", instant(9))
            if items:
                with pytest.raises(RuntimeError, match="pending"):
                    await owner.finish()
                resolutions = tuple(AccountingResolution(item, "written") for item in items)

                def write(connection):
                    connection.execute("CREATE TABLE accounted_audits (id INTEGER)").close()
                    return TransactionResult(AccountedSQLResult(resolutions), True)

                async with host.exclusive():
                    attempt = inventory.dispatch(host, "audit", resolutions, write)
                    completion = await host.wait(attempt)
                    assert completion.error is None
                    inventory.settle(host, attempt, completion, retained=False)
            assert not await owner.finish()
            assert await asyncio.to_thread(disk_rows, path) == (((instant(9),),), ())
        finally:
            await runtime.aclose()
