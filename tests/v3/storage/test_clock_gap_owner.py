"""Clock correction boundaries are accounted only after matched SQLite writes."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.clock_gap_owner import ClockGapOwner
from custom_components.heima.v3.storage.clock_gaps import clock_gap_observation_coverage
from custom_components.heima.v3.storage.sqlite_clock_gaps import (
    ClockGapBoundaryWrite,
    prepare_clock_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

T0 = EvidenceInstant("2026-10-22T08:00:00.000000+00:00")
T10 = EvidenceInstant("2026-10-22T08:00:10.000000+00:00")
T11 = EvidenceInstant("2026-10-22T08:00:11.000000+00:00")
T20 = EvidenceInstant("2026-10-22T08:00:20.000000+00:00")


def host(path):
    with sqlite3.connect(path, autocommit=True) as connection:
        connection.execute("BEGIN IMMEDIATE")
        prepare_clock_gap_schema(connection)
        connection.execute("COMMIT")
    return SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=0))


def forward_tick():
    clock = CycleClock()
    clock.next_cycle(T0, 0)
    return clock.next_cycle(T10, 1_000_000_000)


async def settle_all(owner, worker):
    outcomes = []
    while (attempt := owner.dispatch()) is not None:
        completion = await worker.wait(attempt)
        assert completion.error is None
        outcomes.append(owner.settle(attempt, completion))
    return outcomes


@pytest.mark.asyncio
async def test_forward_gap_needs_both_boundaries_and_matched_receipts(tmp_path):
    path = tmp_path / "clock.db"
    worker = host(path)
    inventory = AccountingInventory()
    owner = ClockGapOwner("run", inventory, worker)
    tick = forward_tick()
    owner.observe(tick.comparison)
    owner.finish_at_cycle(tick)
    request = HistoryInterval(T11, T20, True, True)
    try:
        async with worker.exclusive():
            assert inventory.through_sequence == 2
            assert not owner.pending_boundaries_acknowledged
            assert (
                clock_gap_observation_coverage(request, owner.durabilities[0]).status
                == "incomplete"
            )
            first = owner.dispatch()
            assert first is not None
            with pytest.raises(RuntimeError, match="already active"):
                owner.dispatch()
            owner.settle(first, await worker.wait(first))
            assert not owner.pending_boundaries_acknowledged
            assert (
                clock_gap_observation_coverage(request, owner.durabilities[0]).status
                == "incomplete"
            )
            second = owner.dispatch()
            assert second is not None
            owner.settle(second, await worker.wait(second))
            assert owner.pending_boundaries_acknowledged
            assert (
                clock_gap_observation_coverage(request, owner.durabilities[0]).status == "complete"
            )
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT boundary, when_utc FROM clock_gap_boundaries_v1 ORDER BY boundary DESC"
                ).fetchall() == [("opening", T0), ("closing", T10)]
    finally:
        await worker.aclose()


@pytest.mark.asyncio
async def test_periodic_check_ends_on_next_cycle_and_independent_ids(tmp_path):
    worker = host(tmp_path / "clock.db")
    inventory = AccountingInventory()
    owner = ClockGapOwner("run", inventory, worker)
    clock = CycleClock()
    clock.next_cycle(T0, 0)
    periodic = clock.compare(T10, 1_000_000_000)
    owner.observe(periodic)
    owner.observe(periodic)
    try:
        assert len({gap.gap_id for gap in owner.durabilities}) == 2
        assert all(gap.gap.end is None for gap in owner.durabilities)
        next_tick = clock.next_cycle(T11, 2_000_000_000)
        owner.finish_at_cycle(next_tick)
        assert inventory.through_sequence == 4
        assert all(gap.gap.end == T11 for gap in owner.durabilities)
        async with worker.exclusive():
            await settle_all(owner, worker)
        assert owner.pending_boundaries_acknowledged
    finally:
        await worker.aclose()


@pytest.mark.asyncio
async def test_failed_boundary_keeps_accounting_pending_until_explicit_retry(tmp_path, monkeypatch):
    path = tmp_path / "clock.db"
    worker = host(path)
    inventory = AccountingInventory()
    owner = ClockGapOwner("run", inventory, worker)
    owner.observe(forward_tick().comparison)
    original = ClockGapBoundaryWrite.__call__
    failed = False

    def fail_once(self, connection):
        nonlocal failed
        if not failed:
            failed = True
            original(self, connection)
            raise ValueError("injected before COMMIT")
        return original(self, connection)

    monkeypatch.setattr(ClockGapBoundaryWrite, "__call__", fail_once)
    try:
        async with worker.exclusive():
            first = owner.dispatch()
            assert first is not None
            completion = await worker.wait(first)
            assert isinstance(completion.error, ValueError)
            owner.settle(first, completion)
            assert not owner.pending_boundaries_acknowledged
            assert inventory.ranges()[0].outcome == "pending"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM clock_gap_boundaries_v1"
                ).fetchone() == (0,)
            retry = owner.dispatch(retry_failed=True)
            assert retry is not None
            owner.settle(retry, await worker.wait(retry))
            assert inventory.ranges()[0].outcome == "accounted"
            with pytest.raises(RuntimeError, match="not current"):
                owner.settle(first, completion)
    finally:
        await worker.aclose()


@pytest.mark.asyncio
@given(count=st.integers(min_value=1, max_value=4))
@settings(max_examples=4, deadline=None)
async def test_generated_corrections_keep_distinct_boundary_membership(count):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "clock.db"
        worker = host(path)
        inventory = AccountingInventory()
        owner = ClockGapOwner("run", inventory, worker)
        tick = forward_tick()
        try:
            for _ in range(count):
                owner.observe(tick.comparison)
            assert len(owner.durabilities) == count
            async with worker.exclusive():
                await settle_all(owner, worker)
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM clock_gap_boundaries_v1"
                ).fetchone() == (2 * count,)
            assert inventory.through_sequence == 2 * count
        finally:
            await worker.aclose()
