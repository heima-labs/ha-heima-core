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
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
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
from custom_components.heima.v3.storage.storage_format import V3_STORAGE_FORMAT
from tests.v3.support.continuity_accounting import instant


def prepared(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        lambda connection: connection.execute(f"PRAGMA user_version = {V3_STORAGE_FORMAT}").close()
    )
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


def state(room, when, value):
    return build_house_fact(
        fact_type="signal",
        value=value,
        where=Location("room", room_id=room),
        when=instant(when),
        source=FactSource("sensor", "sensor.a"),
        confidence=1,
        available=True,
    ).fact


def records(path):
    with connect(path) as connection:
        return tuple(connection.execute("SELECT * FROM clean_shutdown_markers_v1"))


def snapshot_prepared(path, *, changed=False, old_absent=False):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        lambda connection: connection.execute(f"PRAGMA user_version = {V3_STORAGE_FORMAT}").close()
    )
    writer.run(prepare_continuity_watermark_schema)
    writer.run(prepare_process_interruption_schema)
    writer.run(prepare_cycle_batch_schema)
    first = state("a", 5, "old")
    old_b = state("b", 5, "stale")
    first_items = (prepare_pending_fact(first, AppendOrder(1, 1), "state"),)
    if old_absent:
        first_items += (prepare_pending_fact(old_b, AppendOrder(1, 2), "state"),)
    writer.run(
        CycleFactBatchWrite(
            "run-one",
            CycleCommitMarker(1, instant(5)),
            first_items,
        )
    )
    second = state("a", 6, "new") if changed else None
    writer.run(
        CycleFactBatchWrite(
            "run-one",
            CycleCommitMarker(2, instant(6)),
            () if second is None else (prepare_pending_fact(second, AppendOrder(2, 1), "state"),),
        )
    )
    inventory = AccountingInventory()
    inventory.freeze_orderly_drain(instant(7))
    proof = inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    writer.run(compose_orderly_observation_stop("run-one", proof))
    a, b = fact_identity_key(first), fact_identity_key(old_b)
    previous = PreviousCycleOwner((a, b))
    previous.seal(1, instant(5), ((a, first), (b, None)))
    previous.seal(2, instant(6), ((a, first), (b, None)))
    return writer, previous.snapshot(), first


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


def test_snapshot_keeps_exact_present_and_absent_previous_keys(tmp_path):
    path = tmp_path / "snapshot.db"
    writer, snapshot, first = snapshot_prepared(path, old_absent=True)
    clean = CleanCycleMarker("run-one", 2, instant(6), "generation-one")
    operation = RecordCleanCycleMarker(clean, instant(7), snapshot)
    assert writer.run(operation).recorded
    assert not writer.run(operation).recorded
    opening = writer.run(OpenStartupInterruption())
    assert opening.consumed_clean_cycle == clean
    assert len(opening.consumed_snapshot_rows) == 2
    present, absent = opening.consumed_snapshot_rows
    assert present.fact_type == absent.fact_type == "signal"
    assert present.fact_bytes is not None and first.value == "old"
    assert absent.fact_bytes is None
    with connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM clean_cycle_snapshot_v1").fetchone() == (0,)


def test_snapshot_rejects_old_value_when_later_durable_state_changed(tmp_path):
    path = tmp_path / "stale-snapshot.db"
    writer, snapshot, _first = snapshot_prepared(path, changed=True)
    clean = CleanCycleMarker("run-one", 2, instant(6), "generation-one")
    with pytest.raises(ValueError, match="latest durable state"):
        writer.run(RecordCleanCycleMarker(clean, instant(7), snapshot))
    assert records(path) == ()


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


@pytest.mark.asyncio
async def test_matching_clean_restart_pre_hydrates_exact_previous_values(tmp_path):
    path = tmp_path / "hydrated.db"

    def prepare_disk():
        writer, snapshot, _first = snapshot_prepared(path, old_absent=True)
        clean = CleanCycleMarker("run-one", 2, instant(6), "generation-one")
        writer.run(RecordCleanCycleMarker(clean, instant(7), snapshot))
        writer.close()
        return tuple(snapshot.declared)

    declared = await asyncio.to_thread(prepare_disk)
    runtime = await start_ha_runtime(path)
    previous = PreviousCycleOwner(declared)
    try:
        assert runtime.prehydrate_previous_cycle(
            previous,
            active_generation_id="generation-one",
            value_decoder=lambda _kind, value: value,
        )
        by_room = {key.where.room_id: previous.snapshot().read(key) for key in declared}
        assert by_room["a"] is not None and by_room["a"].value == "old"
        assert by_room["b"] is None
        with pytest.raises(RuntimeError, match="already attempted"):
            runtime.prehydrate_previous_cycle(
                previous,
                active_generation_id="generation-one",
                value_decoder=lambda _kind, value: value,
            )
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_changed_generation_does_not_pre_hydrate_previous_values(tmp_path):
    path = tmp_path / "generation.db"

    def prepare_disk():
        writer, snapshot, _first = snapshot_prepared(path)
        writer.run(
            RecordCleanCycleMarker(
                CleanCycleMarker("run-one", 2, instant(6), "generation-one"),
                instant(7),
                snapshot,
            )
        )
        writer.close()
        return tuple(snapshot.declared)

    declared = await asyncio.to_thread(prepare_disk)
    runtime = await start_ha_runtime(path)
    previous = PreviousCycleOwner(declared)
    try:
        assert not runtime.prehydrate_previous_cycle(
            previous,
            active_generation_id="generation-two",
            value_decoder=lambda _kind, value: value,
        )
        assert previous.snapshot().records == {}
    finally:
        await runtime.aclose()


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
