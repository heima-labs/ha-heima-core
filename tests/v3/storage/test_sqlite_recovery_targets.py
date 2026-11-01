"""Durable recovery target partition shares the observation checkpoint commit."""

import sqlite3

import pytest

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_recovery_checkpoint_schema,
    prepare_recovery_target_checkpoint,
    prepare_recovery_targets,
    read_recovery_target_snapshots,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.storage.test_recovery_checkpoint_owner import prepared_host
from tests.v3.storage.test_sqlite_recovery_checkpoint import make_prepared

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:01.000000+00:00")


def target(value: str = "true") -> RecoveryTargetSnapshot:
    return RecoveryTargetSnapshot(
        "light.a",
        "main",
        "light.kitchen",
        "light.state.v1",
        (RecoveryFacetBaseline("on", value, WHEN, "direct", None, None, "admin_command"),),
        "reconcile",
        "fp-a",
    )


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_recovery_checkpoint_schema)
    return result


def test_target_partition_roundtrips_and_exact_replay(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        entries = make_prepared(("sensor.a",), {"sensor.a": {"state": "on"}})
        targets = prepare_recovery_targets((target(),))
        assert durable.run(ReplaceCriticalCheckpointEntries(WHEN, entries, targets))
        assert durable.run(read_recovery_target_snapshots) == (target(),)
        assert not durable.run(ReplaceCriticalCheckpointEntries(WHEN, entries, targets))
        with pytest.raises(ValueError, match="different content"):
            durable.run(
                ReplaceCriticalCheckpointEntries(
                    WHEN, entries, prepare_recovery_targets((target("false"),))
                )
            )
        durable.close()
        durable = writer(path)
        assert durable.run(read_recovery_target_snapshots) == (target(),)
    finally:
        durable.close()


def test_new_tick_replaces_targets_atomically_with_observations(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        first = make_prepared(("sensor.a",), {"sensor.a": {"state": "on"}})
        second = make_prepared(("sensor.a",), {"sensor.a": {"state": "off"}})
        durable.run(
            ReplaceCriticalCheckpointEntries(WHEN, first, prepare_recovery_targets((target(),)))
        )

        def fail_after_replace(connection):
            ReplaceCriticalCheckpointEntries(LATER, second, prepare_recovery_targets(()))(
                connection
            )
            raise RuntimeError("abort whole checkpoint")

        with pytest.raises(RuntimeError, match="abort whole"):
            durable.run(fail_after_replace)
        durable.close()
        durable = writer(path)
        assert durable.run(read_recovery_target_snapshots) == (target(),)
        durable.run(ReplaceCriticalCheckpointEntries(LATER, second, prepare_recovery_targets(())))
        assert durable.run(read_recovery_target_snapshots) == ()
    finally:
        durable.close()


def test_corrupt_or_oversized_target_is_denied(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        entries = make_prepared((), {})
        durable.run(
            ReplaceCriticalCheckpointEntries(WHEN, entries, prepare_recovery_targets((target(),)))
        )
        with sqlite3.connect(path) as connection:
            connection.execute(
                "UPDATE recovery_checkpoint_targets_v1 SET envelope_bytes = ?",
                (b'{"snapshot":{"actuator_id":"light.a","actuator_id":"other"}}',),
            )
        with pytest.raises(ValueError):
            durable.run(read_recovery_target_snapshots)
        with pytest.raises(ValueError, match="8 KiB"):
            prepare_recovery_target_checkpoint(
                RecoveryTargetSnapshot(
                    "light.a",
                    "main",
                    "light.kitchen",
                    "light.state.v1",
                    (
                        RecoveryFacetBaseline(
                            "on",
                            '"' + "x" * 8192 + '"',
                            WHEN,
                            "direct",
                            None,
                            None,
                            "admin_command",
                        ),
                    ),
                    "reconcile",
                    "fp-a",
                )
            )
    finally:
        durable.close()


@pytest.mark.asyncio
async def test_target_only_change_coalesces_until_next_checkpoint_tick(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            observation_set = make_prepared((), {}).observation_set
            owner = RecoveryCheckpointOwner(host, observation_set)
            owner.stage_targets((target(),))
            owner.stage_targets((target("false"),))
            assert owner.dirty
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone() == (0,)
            attempt = owner.dispatch_tick(WHEN)
            assert attempt is not None
            owner.settle(attempt, await host.wait(attempt))
            assert not owner.dirty
            assert owner.dispatch_tick(LATER) is None
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert read_recovery_target_snapshots(connection) == (target("false"),)
                connection.commit()
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_target_checkpoint_retries_original_then_accepts_newer_stage(
    tmp_path, monkeypatch
):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            owner = RecoveryCheckpointOwner(host, make_prepared((), {}).observation_set)
            owner.stage_targets((target(),))
            original = ReplaceCriticalCheckpointEntries.__call__
            attempts = 0

            def fail_once(operation, connection):
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    raise OSError("simulated target write failure")
                return original(operation, connection)

            monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", fail_once)
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.stage_targets((target("false"),))
            failed = await host.wait(first)
            owner.settle(first, failed)
            assert owner.failed_pending
            retry = owner.retry()
            owner.settle(retry, await host.wait(retry))
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert read_recovery_target_snapshots(connection) == (target(),)
                connection.commit()
            assert owner.dirty
            next_tick = owner.dispatch_tick(LATER)
            assert next_tick is not None
            owner.settle(next_tick, await host.wait(next_tick))
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert read_recovery_target_snapshots(connection) == (target("false"),)
                connection.commit()
    finally:
        await host.aclose()
