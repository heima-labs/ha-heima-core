"""Durable startup opening through the same worker used by the HA boundary."""

import asyncio
import sqlite3
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import startup
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.runtime.recovery_confirmation import RecoveryConfirmationOwner
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    stage_layer4_semantic_record,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_recovery_targets,
)
from custom_components.heima.v3.storage.sqlite_recovery_confirmation import (
    WriteRecoveryConfirmationTransition,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from tests.v3.storage.test_sqlite_recovery_checkpoint import make_prepared
from tests.v3.storage.test_sqlite_recovery_confirmation import proposal
from tests.v3.storage.test_sqlite_recovery_targets import target
from tests.v3.support.layer4_semantic_record import stage as _stage


@pytest.mark.asyncio
async def test_fresh_start_opens_one_durable_process_gap(tmp_path):
    path = tmp_path / "v3.sqlite3"
    owner = await start_ha_runtime(path)
    try:
        assert owner.interruption_id == 1
        assert owner.stored_composition is None
        assert owner.durable_clock_floor is None
        assert owner.cycle_clock.previous_instant is None
        assert owner.cycle_clock is owner.cycle_clock
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT interruption_id, start_at, open_slot FROM process_interruptions_v1"
            ).fetchall() == [(1, None, 1)]
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'continuity_watermark_v1'"
            ).fetchone() == ("continuity_watermark_v1",)
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'composed_generations_v1'"
            ).fetchone() == ("composed_generations_v1",)
            assert {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE name IN "
                    "('cycle_facts_v1', 'cycle_commit_markers_v1')"
                )
            } == {"cycle_facts_v1", "cycle_commit_markers_v1"}
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
            assert {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE name IN "
                    "('clock_gap_boundaries_v1', 'loss_stream_bindings_v1', "
                    "'stream_queue_losses_v1', 'global_queue_loss_epochs_v1', "
                    "'global_queue_loss_closures_v1', 'state_baseline_seeds_v1')"
                )
            } == {
                "clock_gap_boundaries_v1",
                "loss_stream_bindings_v1",
                "stream_queue_losses_v1",
                "global_queue_loss_epochs_v1",
                "global_queue_loss_closures_v1",
                "state_baseline_seeds_v1",
            }
    finally:
        await owner.aclose()


@pytest.mark.asyncio
async def test_recovery_bootstrap_reads_three_partitions_without_activating_requests(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    assert (await first.read_recovery_bootstrap()).critical is None
    await first.aclose()
    entries = make_prepared(("sensor.a",), {"sensor.a": {"state": "on"}})
    confirmation_owner = RecoveryConfirmationOwner(run_id="run-before-restart")
    opening = confirmation_owner.begin_outcome(
        proposal(),
        generation_fingerprint="generation-a",
        now=EvidenceInstant("2026-10-22T12:00:00.000000+00:00"),
        monotonic_ns=0,
    )
    assert opening is not None

    def persist_recovery():
        durable = SQLiteTransactionWriter(path, busy_timeout_ms=5000)

        def seed(connection):
            ReplaceCriticalCheckpointEntries(
                EvidenceInstant("2026-10-22T12:00:00.000000+00:00"),
                entries,
                prepare_recovery_targets((target(),)),
            )(connection)
            WriteRecoveryConfirmationTransition(opening)(connection)

        try:
            durable.run(seed)
        finally:
            durable.close()

    await asyncio.to_thread(persist_recovery)
    restarted = await start_ha_runtime(path)
    try:
        snapshot = await restarted.read_recovery_bootstrap()
        assert snapshot.critical is not None
        assert snapshot.critical.for_observation_set(entries.observation_set) is not None
        assert snapshot.targets == (target(),)
        assert len(snapshot.confirmations) == 1
        assert snapshot.confirmations[0].request.request_id == opening.request.request_id
        assert snapshot.confirmations[0].request.state == "open"
        assert await restarted.read_recovery_bootstrap() == snapshot
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "wall,expected,discontinuity",
    [
        (
            "2026-10-20T00:00:03.000000+00:00",
            "2026-10-20T00:00:05.000001+00:00",
            "backward",
        ),
        ("2026-10-20T00:00:05.000000+00:00", "2026-10-20T00:00:05.000001+00:00", None),
        ("2026-10-20T00:00:07.000000+00:00", "2026-10-20T00:00:07.000000+00:00", None),
    ],
)
async def test_restart_seeds_cycle_clock_from_latest_durable_boundary(
    tmp_path, wall, expected, discontinuity
):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()

    def seed_boundaries():
        writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
        try:
            writer.run(
                lambda connection: connection.execute(
                    "INSERT INTO cycle_commit_markers_v1 VALUES ('run', 1, ?)",
                    ("2026-10-20T00:00:04.000000+00:00",),
                ).close()
            )
            writer.run(
                lambda connection: connection.execute(
                    "INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'opening', ?, 1)",
                    ("2026-10-20T00:00:05.000000+00:00",),
                ).close()
            )
        finally:
            writer.close()

    await asyncio.to_thread(seed_boundaries)
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.durable_clock_floor == "2026-10-20T00:00:05.000000+00:00"
        tick = restarted.cycle_clock.next_cycle(EvidenceInstant(wall), 0)
        assert tick.when == expected
        assert tick.comparison.discontinuity == discontinuity
        assert restarted.cycle_clock.previous_instant == expected
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_startup_stages_complete_a3_history_schema(tmp_path):
    path = tmp_path / "v3.sqlite3"
    owner = await start_ha_runtime(path)
    try:
        with sqlite3.connect(path) as connection:
            names = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_schema WHERE type IN ('table', 'index')"
                )
            }
        assert {
            "state_baseline_seed_history_v1",
            "source_age_gap_boundaries_v1",
            "source_age_gap_pruning_floor_v1",
            "fact_type_time_pruning_v1",
            "stream_early_pruning_v1",
            "cycle_facts_history_lookup_v1",
            "recovery_checkpoint_v2",
            "recovery_checkpoint_entities_v2",
            "recovery_checkpoint_targets_v1",
            "recovery_confirmation_requests_v1",
            "recovery_confirmation_one_open_v1",
        } <= names
    finally:
        await owner.aclose()


@pytest.mark.asyncio
async def test_restart_reads_persisted_candidate_without_activating_it(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()
    semantic = _stage(())
    refs = tuple(
        LayerGenerationRef(
            f"layer{number}",
            f"generation-{number}",
            sha256(canonical_json_bytes({"id": f"generation-{number}"})).hexdigest()
            if number == 2
            else semantic.generation_fingerprint
            if number == 4
            else f"fingerprint-{number}",
        )
        for number in range(2, 7)
    )
    manifest = ComposedGenerationManifest(
        "composition-1",
        None,
        refs,
        stage_composed_impact(None, refs, ()).fingerprint,
        (),
        "system",
        EvidenceInstant("2026-10-18T12:00:00.000000+00:00"),
    )

    def persist_candidate():
        writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
        try:
            writer.run(
                ComposedGenerationWrite(
                    manifest,
                    tuple(
                        stage_layer4_semantic_record(ref.generation_id, semantic)
                        if ref.layer == "layer4"
                        else stage_layer_record(ref, {"id": ref.generation_id})
                        for ref in refs
                    ),
                    (),
                )
            )
        finally:
            writer.close()

    await asyncio.to_thread(persist_candidate)
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.interruption_id == 1
        assert restarted.stored_composition is not None
        assert restarted.stored_composition.manifest == manifest
        assert tuple(layer.ref for layer in restarted.stored_composition.layers) == refs
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_restart_rejects_corrupt_persisted_composition(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()
    with sqlite3.connect(path) as connection:
        connection.execute(
            """INSERT INTO composed_generations_v1
               (composed_generation_id, previous_composed_generation_id,
                manifest_bytes, effective_at)
               VALUES ('broken', NULL, x'7b7d', '2026-10-18T12:00:00.000000+00:00')"""
        )
    with pytest.raises(RuntimeError, match="startup state could not be read"):
        await start_ha_runtime(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT interruption_id, open_slot FROM process_interruptions_v1"
        ).fetchall() == [(1, 1)]


@pytest.mark.asyncio
async def test_restart_rejects_corrupt_durable_clock_boundary(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO clock_gap_boundaries_v1 VALUES ('gap', 'opening', 'invalid', 1)"
        )
    with pytest.raises(RuntimeError, match="startup state could not be read"):
        await start_ha_runtime(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT interruption_id, open_slot FROM process_interruptions_v1"
        ).fetchall() == [(1, 1)]


@pytest.mark.asyncio
async def test_unclean_restart_reuses_one_open_gap(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    try:
        first_id = first.interruption_id
    finally:
        await first.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.interruption_id == first_id
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM process_interruptions_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "missing_table",
    [
        "cycle_facts_v1",
        "cycle_commit_markers_v1",
        "clock_gap_boundaries_v1",
        "loss_stream_bindings_v1",
        "stream_queue_losses_v1",
        "global_queue_loss_epochs_v1",
        "global_queue_loss_closures_v1",
        "state_baseline_seeds_v1",
        "state_baseline_seed_history_v1",
        "source_age_gap_boundaries_v1",
        "source_age_gap_pruning_floor_v1",
        "fact_type_time_pruning_v1",
        "stream_early_pruning_v1",
        "recovery_checkpoint_v2",
        "recovery_checkpoint_entities_v2",
        "recovery_checkpoint_targets_v1",
        "recovery_confirmation_requests_v1",
    ],
)
async def test_restart_restores_each_missing_persistence_table_without_closing_gap(
    tmp_path, missing_table
):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()
    with sqlite3.connect(path) as connection:
        connection.execute(f"DROP TABLE {missing_table}")
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.interruption_id == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = ?", (missing_table,)
            ).fetchone() == (missing_table,)
            assert connection.execute(
                "SELECT count(*) FROM process_interruption_closures_v1"
            ).fetchone() == (0,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_restart_restores_missing_history_index(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    await first.aclose()
    with sqlite3.connect(path) as connection:
        connection.execute("DROP INDEX cycle_facts_history_lookup_v1")
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.interruption_id == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'cycle_facts_history_lookup_v1'"
            ).fetchone() == ("cycle_facts_history_lookup_v1",)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_failed_cycle_schema_prepare_does_not_open_a_process_gap(tmp_path, monkeypatch):
    path = tmp_path / "v3.sqlite3"
    original = startup.prepare_cycle_batch_schema

    def fail_after_prepare(connection):
        original(connection)
        raise RuntimeError("injected cycle schema failure")

    monkeypatch.setattr(startup, "prepare_cycle_batch_schema", fail_after_prepare)
    with pytest.raises(RuntimeError, match="schema could not be committed"):
        await start_ha_runtime(path)
    with sqlite3.connect(path) as connection:
        assert (
            connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'cycle_facts_v1'"
            ).fetchone()
            is None
        )
        assert (
            connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'process_interruptions_v1'"
            ).fetchone()
            is None
        )


@pytest.mark.asyncio
@given(restarts=st.integers(min_value=1, max_value=5))
@settings(max_examples=5, deadline=None)
async def test_any_bounded_repeated_unclean_start_preserves_one_gap(restarts):
    with TemporaryDirectory(prefix="heima-v3-restart-property-") as directory:
        path = Path(directory) / "v3.sqlite3"
        for _ in range(restarts):
            owner = await start_ha_runtime(path)
            assert owner.interruption_id == 1
            await owner.aclose()
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM process_interruptions_v1"
            ).fetchone() == (1,)


@pytest.mark.asyncio
async def test_unwritable_path_refuses_startup(tmp_path):
    path = tmp_path / "missing" / "v3.sqlite3"
    with pytest.raises(RuntimeError, match="storage format could not be read"):
        await start_ha_runtime(path)
    assert not path.exists()


@pytest.mark.asyncio
async def test_cancelled_bootstrap_waits_for_its_sql_and_leaves_no_open_gap(tmp_path, monkeypatch):
    entered = Event()
    release = Event()
    original = startup._prepare_startup_schema

    def held_schema(connection):
        entered.set()
        if not release.wait(5):
            raise TimeoutError("test worker was not released")
        return original(connection)

    monkeypatch.setattr(startup, "_prepare_startup_schema", held_schema)
    path = tmp_path / "v3.sqlite3"
    task = asyncio.create_task(start_ha_runtime(path))
    assert await asyncio.to_thread(entered.wait, 5)
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM process_interruptions_v1").fetchone() == (
            0,
        )
