"""A3 matched watermark owner over the real serialized SQLite writer."""

from contextlib import closing
from functools import partial
from sqlite3 import connect

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from custom_components.heima.v3.storage.continuity_watermark_owner import (
    ContinuityWatermarkOwner,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkResult,
    ContinuityWatermarkWrite,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult
from tests.v3.storage.test_sqlite_transactions import faulty_connection

FIRST = "2026-10-20T10:00:00.000000+00:00"
SECOND = "2026-10-20T10:01:00.000000+00:00"


def make_host(path):
    with closing(connect(path, autocommit=True)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        prepare_continuity_watermark_schema(connection)
        connection.execute(
            "CREATE TABLE IF NOT EXISTS test_obligations (sequence INTEGER PRIMARY KEY, outcome TEXT)"
        )
        connection.execute("COMMIT")
    return SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))


def durable_watermark(path):
    with closing(connect(path, autocommit=True)) as connection:
        return tuple(connection.execute("SELECT observed_at FROM continuity_watermark_v1"))


async def account(inventory, host, resolutions):
    def write(connection):
        connection.executemany(
            "INSERT INTO test_obligations VALUES (?, ?)",
            ((item.item.sequence, item.outcome) for item in resolutions),
        ).close()
        return TransactionResult(AccountedSQLResult(resolutions), True)

    attempt = inventory.dispatch(host, "facts", resolutions, write)
    completion = await host.wait(attempt)
    assert completion.error is None
    inventory.settle(host, attempt, completion, retained=False)


async def test_empty_period_and_accounted_hold_loss_advance_only_after_receipt(tmp_path):
    path = tmp_path / "watermark.db"
    host = make_host(path)
    inventory = AccountingInventory()
    owner = ContinuityWatermarkOwner(inventory, host)
    try:
        async with host.exclusive():
            empty = owner.dispatch(FIRST, inventory_complete=True, producer_blocked_at=None)
            assert empty is not None
            assert inventory.retired_through == 0
            completion = await host.wait(empty)
            owner.settle(empty, completion)
            assert durable_watermark(path) == ((FIRST,),)

            audit = inventory.register("audit")
            loss = inventory.register("loss")
            assert owner.dispatch(SECOND, inventory_complete=True, producer_blocked_at=None) is None
            assert durable_watermark(path) == ((FIRST,),)
            await account(
                inventory,
                host,
                (
                    AccountingResolution(audit, "loss_declared"),
                    AccountingResolution(loss, "written"),
                ),
            )
            attempt = owner.dispatch(SECOND, inventory_complete=True, producer_blocked_at=None)
            assert attempt is not None
            assert inventory.retired_through == 0
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle(attempt, completion)
            assert inventory.retired_through == 2
            assert durable_watermark(path) == ((SECOND,),)
    finally:
        await host.aclose()


@pytest.mark.parametrize(
    "inventory_complete,blocked,allowed",
    [(False, None, False), (True, FIRST, False), (True, SECOND, True), (True, None, True)],
)
async def test_inventory_and_producer_blocker_decision_table(
    tmp_path, inventory_complete, blocked, allowed
):
    path = tmp_path / "blocked.db"
    host = make_host(path)
    owner = ContinuityWatermarkOwner(AccountingInventory(), host)
    try:
        async with host.exclusive():
            attempt = owner.dispatch(
                FIRST, inventory_complete=inventory_complete, producer_blocked_at=blocked
            )
            assert (attempt is not None) is allowed
            if attempt is not None:
                completion = await host.wait(attempt)
                owner.settle(attempt, completion)
            assert bool(durable_watermark(path)) is allowed
    finally:
        await host.aclose()


@pytest.mark.parametrize(
    "stage,already_durable", [("commit_before", False), ("commit_after", True)]
)
async def test_uncertain_write_retries_same_boundary_before_new_tick(
    tmp_path, monkeypatch, stage, already_durable
):
    path = tmp_path / "uncertain.db"
    first_host = make_host(path)
    inventory = AccountingInventory()
    item = inventory.register("audit")
    async with first_host.exclusive():
        await account(inventory, first_host, (AccountingResolution(item, "written"),))
    await first_host.aclose()
    faults = {stage}
    faulty_connection(monkeypatch, faults)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = ContinuityWatermarkOwner(inventory, host)
    try:
        async with host.exclusive():
            attempt = owner.dispatch(FIRST, inventory_complete=True, producer_blocked_at=None)
            assert attempt is not None
            completion = await host.wait(attempt)
            assert completion.error is not None
            owner.settle(attempt, completion)
            assert bool(durable_watermark(path)) is already_durable
            assert inventory.retired_through == 0
            with pytest.raises(RuntimeError, match="Retry"):
                owner.dispatch(SECOND, inventory_complete=True, producer_blocked_at=None)
            faults.clear()
            retry = owner.retry()
            completion = await host.wait(retry)
            assert completion.error is None and completion.value.advanced is not already_durable
            outcome = owner.settle(retry, completion)
            assert (outcome is None) is already_durable
            assert inventory.retired_through == 1
            assert durable_watermark(path) == ((FIRST,),)
            later = owner.dispatch(SECOND, inventory_complete=True, producer_blocked_at=None)
            assert later is not None
            owner.settle(later, await host.wait(later))
            assert durable_watermark(path) == ((SECOND,),)
    finally:
        await host.aclose()


async def test_receipt_instant_rejects(tmp_path, monkeypatch):
    path = tmp_path / "receipt.db"
    host = make_host(path)
    inventory = AccountingInventory()
    owner = ContinuityWatermarkOwner(inventory, host)
    false_receipt = ContinuityWatermarkResult(SECOND, False)
    monkeypatch.setattr(ContinuityWatermarkWrite, "__call__", lambda _self, _c: false_receipt)
    try:
        async with host.exclusive():
            attempt = owner.dispatch(FIRST, inventory_complete=True, producer_blocked_at=None)
            assert attempt is not None
            completion = await host.wait(attempt)
            assert completion.error is None
            with pytest.raises(RuntimeError, match="receipt differs"):
                owner.settle(attempt, completion)
            assert inventory.retired_through == 0
    finally:
        await host.aclose()


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=15), st.integers(min_value=0, max_value=14))
async def test_generated_pending_hole_never_advances_past_it(count, hole):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / "generated.db"
        host = make_host(path)
        inventory = AccountingInventory()
        owner = ContinuityWatermarkOwner(inventory, host)
        items = [inventory.register("audit") for _ in range(count)]
        missing = hole % count
        try:
            async with host.exclusive():
                if count > 1:
                    await account(
                        inventory,
                        host,
                        tuple(
                            AccountingResolution(item, "written")
                            for position, item in enumerate(items)
                            if position != missing
                        ),
                    )
                assert (
                    owner.dispatch(FIRST, inventory_complete=True, producer_blocked_at=None) is None
                )
                assert durable_watermark(path) == ()
                await account(inventory, host, (AccountingResolution(items[missing], "written"),))
                attempt = owner.dispatch(FIRST, inventory_complete=True, producer_blocked_at=None)
                assert attempt is not None
                owner.settle(attempt, await host.wait(attempt))
                assert inventory.retired_through == count
        finally:
            await host.aclose()
