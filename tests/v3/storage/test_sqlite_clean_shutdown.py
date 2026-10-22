"""Single-use clean-cycle marker and startup atomic consumption on disk."""

import asyncio
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.sqlite_clean_shutdown import (
    CleanCycleMarker,
    RecordCleanCycleMarker,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    OpenStartupInterruption,
    compose_orderly_observation_stop,
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.storage.test_continuity_accounting import instant


def prepared(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(prepare_continuity_watermark_schema)
    writer.run(prepare_process_interruption_schema)
    writer.run(prepare_cycle_batch_schema)
    writer.run(CycleFactBatchWrite("run-one", CycleCommitMarker(1, instant(5)), ()))
    inventory = AccountingInventory()
    inventory.freeze_orderly_drain(instant(7))
    proof = inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    writer.run(compose_orderly_observation_stop("run-one", proof))
    return writer


def marker():
    return CleanCycleMarker("run-one", 1, instant(5), "generation-one")


def records(path):
    with connect(path) as connection:
        return tuple(connection.execute("SELECT * FROM clean_shutdown_markers_v1"))


def test_clean_marker_is_written_after_stop_and_consumed_with_startup_opening(tmp_path):
    path = tmp_path / "clean.db"
    writer = prepared(path)
    operation = RecordCleanCycleMarker(marker(), instant(7))
    assert writer.run(operation).recorded
    assert not writer.run(operation).recorded
    assert records(path)
    opening = writer.run(OpenStartupInterruption())
    assert opening.start_at == instant(7)
    assert opening.consumed_clean_cycle == marker()
    assert records(path) == ()
    repeated = writer.run(OpenStartupInterruption())
    assert repeated.consumed_clean_cycle is None


@pytest.mark.asyncio
async def test_ha_startup_exposes_only_once_the_consumed_candidate(tmp_path):
    path = tmp_path / "ha-clean.db"

    def prepare_disk():
        writer = prepared(path)
        writer.run(RecordCleanCycleMarker(marker(), instant(7)))
        writer.close()

    await asyncio.to_thread(prepare_disk)
    runtime = await start_ha_runtime(path)
    try:
        assert runtime.consumed_clean_cycle == marker()
        assert await asyncio.to_thread(records, path) == ()
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.consumed_clean_cycle is None
    finally:
        await restarted.aclose()


def test_rollback_of_startup_opening_preserves_single_use_marker(tmp_path):
    path = tmp_path / "rollback.db"
    writer = prepared(path)
    writer.run(RecordCleanCycleMarker(marker(), instant(7)))

    def fail_after_open(connection):
        OpenStartupInterruption()(connection)
        raise RuntimeError("opening rollback")

    with pytest.raises(RuntimeError, match="opening rollback"):
        writer.run(fail_after_open)
    assert records(path)
    reopened = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    assert reopened.run(OpenStartupInterruption()).consumed_clean_cycle == marker()


@pytest.mark.parametrize("defect", ["wrong_cycle", "wrong_stop", "wrong_run"])
def test_marker_write_rejects_unmatched_durable_boundary(tmp_path, defect):
    path = tmp_path / "mismatch.db"
    writer = prepared(path)
    candidate = marker()
    if defect == "wrong_cycle":
        candidate = CleanCycleMarker("run-one", 2, instant(5), "generation-one")
    elif defect == "wrong_run":
        candidate = CleanCycleMarker("run-two", 1, instant(5), "generation-one")
    stopped_at = instant(8) if defect == "wrong_stop" else instant(7)
    with pytest.raises(ValueError):
        writer.run(RecordCleanCycleMarker(candidate, stopped_at))
    assert records(path) == ()


@pytest.mark.parametrize("defect", ["wrong_cycle", "wrong_run", "future_completion"])
def test_mismatched_stored_marker_is_consumed_without_hydration(tmp_path, defect):
    path = tmp_path / "stored.db"
    writer = prepared(path)
    candidate = marker()
    if defect == "wrong_cycle":
        candidate = CleanCycleMarker("run-one", 2, instant(5), "generation-one")
    elif defect == "wrong_run":
        candidate = CleanCycleMarker("run-two", 1, instant(5), "generation-one")
    else:
        candidate = CleanCycleMarker("run-one", 1, instant(8), "generation-one")

    def corrupt(connection):
        connection.execute(
            "INSERT INTO clean_shutdown_markers_v1 VALUES (1, ?, ?, ?, ?)",
            (candidate.run_id, candidate.cycle_id, candidate.completed_at, candidate.generation_id),
        ).close()

    writer.run(corrupt)
    opening = writer.run(OpenStartupInterruption())
    assert opening.consumed_clean_cycle is None
    assert opening.start_at == instant(7)
    assert records(path) == ()


@given(cycle=st.integers(min_value=1, max_value=5))
@settings(max_examples=5)
def test_generated_latest_committed_cycle_is_the_only_clean_candidate(cycle):
    with TemporaryDirectory() as directory:
        writer = prepared(Path(directory) / "latest.db")
        for number in range(2, cycle + 1):
            writer.run(CycleFactBatchWrite("run-one", CycleCommitMarker(number, instant(5)), ()))
        candidate = CleanCycleMarker("run-one", cycle, instant(5), "generation-one")
        assert writer.run(RecordCleanCycleMarker(candidate, instant(7))).recorded
        assert writer.run(OpenStartupInterruption()).consumed_clean_cycle == candidate
