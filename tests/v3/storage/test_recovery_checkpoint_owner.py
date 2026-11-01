"""Checkpoint dirty state and matched SQLite retry semantics."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_critical_checkpoint_entries,
    prepare_recovery_checkpoint_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult
from tests.v3.storage.test_sqlite_recovery_checkpoint import make_prepared

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:00.000001+00:00")


async def prepared_host(path):
    host = SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=0))

    def prepare(connection):
        prepare_recovery_checkpoint_schema(connection)
        return TransactionResult(None, True)

    async with host.exclusive():
        attempt = host.dispatch("recovery_checkpoint", prepare, write_pending=True)
        completion = await host.wait(attempt)
        host.settle(attempt, completion, retained=False)
    assert completion.error is None
    return host


def entries(value):
    return make_prepared(("light.hall",), {"light.hall": {"state": value}})


def stored_state(path):
    with sqlite3.connect(path) as connection:
        row = connection.execute(
            "SELECT envelope_bytes FROM recovery_checkpoint_entities_v2 WHERE member_key = 'light.hall'"
        ).fetchone()
        return None if row is None else row[0]


@pytest.mark.asyncio
async def test_clean_tick_has_no_disk_write_and_busy_tick_coalesces(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            owner = RecoveryCheckpointOwner(
                host, make_prepared(("light.hall",), {}).observation_set
            )
            assert owner.dispatch_tick(WHEN) is None
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_v2"
                ).fetchone() == (0,)
            owner.stage(entries("on"))
            owner.stage(entries("off"))
            attempt = owner.dispatch_tick(WHEN)
            assert attempt is not None
            completion = await host.wait(attempt)
            outcome = owner.settle(attempt, completion)
            assert outcome is not None and outcome.outcome == "committed"
            assert b'"off"' in stored_state(path)
            assert b'"on"' not in stored_state(path)
            assert not owner.dirty
            assert owner.dispatch_tick(LATER) is None
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_immediate_normal_snapshot_keeps_target_changes_for_periodic_tick(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            owner = RecoveryCheckpointOwner(host, entries("on").observation_set)
            owner.stage(entries("on"))
            snapshot = RecoveryTargetSnapshot(
                "light.a",
                "main",
                "light.kitchen",
                "light.state.v1",
                (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
                "reconcile",
                "fp-a",
            )
            owner.stage_targets((snapshot,))
            immediate = owner.dispatch_immediate(WHEN)
            owner.settle(immediate, await host.wait(immediate))
            assert b'"on"' in stored_state(path)
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone() == (0,)
            assert owner.dirty
            periodic = owner.dispatch_tick(LATER)
            assert periodic is not None
            owner.settle(periodic, await host.wait(periodic))
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone() == (1,)
            assert not owner.dirty
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_checkpoint_retries_original_then_writes_newer_stage(tmp_path, monkeypatch):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            owner = RecoveryCheckpointOwner(
                host, make_prepared(("light.hall",), {}).observation_set
            )
            owner.stage(entries("first"))
            original = ReplaceCriticalCheckpointEntries.__call__
            failures = 0

            def fail_once(operation, connection):
                nonlocal failures
                failures += 1
                if failures == 1:
                    raise OSError("simulated disk failure")
                return original(operation, connection)

            monkeypatch.setattr(ReplaceCriticalCheckpointEntries, "__call__", fail_once)
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.stage(entries("second"))
            failed = await host.wait(first)
            outcome = owner.settle(first, failed)
            assert outcome is not None and outcome.outcome == "uncertain"
            assert owner.failed_pending and owner.dirty
            assert stored_state(path) is None
            with pytest.raises(RuntimeError, match="Retry"):
                owner.dispatch_tick(LATER)
            retry = owner.retry()
            committed = await host.wait(retry)
            owner.settle(retry, committed)
            assert b'"first"' in stored_state(path)
            assert owner.dirty and not owner.failed_pending
            latest = owner.dispatch_tick(LATER)
            assert latest is not None
            owner.settle(latest, await host.wait(latest))
            assert b'"second"' in stored_state(path)
            assert not owner.dirty
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_checkpoint_write_uses_successor_after_clock_regression(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            observation_set = entries("first").observation_set
            owner = RecoveryCheckpointOwner(host, observation_set)
            owner.stage(entries("first"))
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.settle(first, await host.wait(first))
            owner.stage(entries("second"))
            second = owner.dispatch_tick(WHEN)
            assert second is not None
            owner.settle(second, await host.wait(second))
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT completed_at FROM recovery_checkpoint_v2 WHERE slot = 1"
                ).fetchone() == (LATER,)
            assert b'"second"' in stored_state(path)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_restart_carries_durable_checkpoint_instant_as_floor(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            prepared = entries("first")
            operation = ReplaceCriticalCheckpointEntries(LATER, prepared)
            attempt = host.dispatch(
                "recovery_checkpoint",
                lambda connection: TransactionResult(operation(connection), True),
                write_pending=True,
            )
            completion = await host.wait(attempt)
            host.settle(attempt, completion, retained=False)
            assert completion.error is None
            owner = RecoveryCheckpointOwner(host, prepared.observation_set, committed_at=LATER)
            owner.stage(entries("second"))
            followup = owner.dispatch_tick(WHEN)
            assert followup is not None
            settled = await host.wait(followup)
            owner.settle(followup, settled)
            assert settled.error is None
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT completed_at FROM recovery_checkpoint_v2 WHERE slot = 1"
                ).fetchone() == (EvidenceInstant("2026-10-22T12:00:00.000002+00:00"),)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_checkpoint_floor_requires_durable_time_and_a_successor(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    try:
        async with host.exclusive():
            prepared = entries("first")
            with pytest.raises(ValueError, match="durable instant"):
                RecoveryCheckpointOwner(host, prepared.observation_set, committed=prepared)
            last = EvidenceInstant("9999-12-31T23:59:59.999999+00:00")
            owner = RecoveryCheckpointOwner(host, prepared.observation_set, committed_at=last)
            owner.stage(prepared)
            with pytest.raises(ValueError, match="no canonical successor"):
                owner.dispatch_tick(last)
            assert owner.dirty and not owner.failed_pending
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_changed_set_replaces_old_checkpoint_even_without_new_projections(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            old = entries("old")
            owner = RecoveryCheckpointOwner(host, old.observation_set)
            owner.stage(old)
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.settle(first, await host.wait(first))
            new = make_prepared((), {})
            cutover = RecoveryCheckpointOwner(host, new.observation_set, committed_at=WHEN)
            assert cutover.dirty
            replacement = cutover.dispatch_tick(WHEN)
            assert replacement is not None
            cutover.settle(replacement, await host.wait(replacement))
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_entities_v2"
                ).fetchone() == (0,)
                assert connection.execute(
                    "SELECT observation_set_fingerprint FROM recovery_checkpoint_v2 WHERE slot = 1"
                ).fetchone() == (new.observation_set.fingerprint,)
            assert not cutover.dirty
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_live_generation_cutover_replaces_set_and_drops_incompatible_targets(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            old = entries("old")
            owner = RecoveryCheckpointOwner(host, old.observation_set)
            owner.stage(old)
            target = RecoveryTargetSnapshot(
                "light.a",
                "main",
                "light.kitchen",
                "light.state.v1",
                (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
                "reconcile",
                "fp-old",
            )
            owner.stage_targets((target,))
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.settle(first, await host.wait(first))
            replacement = make_prepared(("sensor.power",), {"sensor.power": {"state": "on"}})
            owner.replace_observation_set(
                replacement, {("light.a", "main"): ("fp-new", "reconcile")}
            )
            assert owner.dirty
            attempt = owner.dispatch_tick(LATER)
            assert attempt is not None
            owner.settle(attempt, await host.wait(attempt))
            with sqlite3.connect(path) as connection:
                members = connection.execute(
                    "SELECT member_key FROM recovery_checkpoint_entities_v2"
                ).fetchall()
                targets = connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone()
            assert members == [("sensor.power",)]
            assert targets == (0,)
            assert not owner.dirty
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12, deadline=None)
@given(st.booleans(), st.booleans(), st.booleans())
async def test_cutover_keeps_target_exactly_for_present_matching_channel(
    include_channel, matching_fingerprint, matching_policy
):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "checkpoint.db"
        host = await prepared_host(path)
        channel = RecoveryObservationMember("light.a/main", "actuator_channel")
        old_set = build_recovery_observation_set("old", (channel,))
        old = prepare_critical_checkpoint_entries(old_set, {channel: {"state": "on"}})
        target = RecoveryTargetSnapshot(
            "light.a",
            "main",
            "light.kitchen",
            "light.state.v1",
            (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
            "reconcile",
            "fp-a",
        )
        try:
            async with host.exclusive():
                owner = RecoveryCheckpointOwner(host, old_set)
                owner.stage(old)
                owner.stage_targets((target,))
                first = owner.dispatch_tick(WHEN)
                assert first is not None
                owner.settle(first, await host.wait(first))
                new_set = build_recovery_observation_set(
                    "new", (channel,) if include_channel else ()
                )
                replacement = prepare_critical_checkpoint_entries(
                    new_set, {channel: {"state": "on"}} if include_channel else {}
                )
                identity = (
                    "fp-a" if matching_fingerprint else "fp-b",
                    "reconcile" if matching_policy else "require_confirmation",
                )
                owner.replace_observation_set(replacement, {("light.a", "main"): identity})
                attempt = owner.dispatch_tick(LATER)
                assert attempt is not None
                owner.settle(attempt, await host.wait(attempt))
                with sqlite3.connect(path) as connection:
                    count = connection.execute(
                        "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                    ).fetchone()[0]
                assert count == int(include_channel and matching_fingerprint and matching_policy)
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_cutover_rejects_an_unsettled_checkpoint_without_changing_active_set(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    try:
        async with host.exclusive():
            old = entries("old")
            owner = RecoveryCheckpointOwner(host, old.observation_set)
            owner.stage(old)
            attempt = owner.dispatch_tick(WHEN)
            assert attempt is not None
            replacement = make_prepared((), {})
            with pytest.raises(RuntimeError, match="Settle the prior checkpoint"):
                owner.replace_observation_set(replacement, {})
            with pytest.raises(ValueError, match="different observation set"):
                owner.stage(replacement)
            owner.settle(attempt, await host.wait(attempt))
            owner.replace_observation_set(replacement, {})
            assert owner.dirty
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_immediate_after_cutover_never_rewrites_invalidated_durable_target(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            channel = RecoveryObservationMember("light.a/main", "actuator_channel")
            old_set = build_recovery_observation_set("old", (channel,))
            old_entries = prepare_critical_checkpoint_entries(old_set, {})
            owner = RecoveryCheckpointOwner(host, old_set)
            owner.stage(old_entries)
            snapshot = RecoveryTargetSnapshot(
                "light.a",
                "main",
                "light.kitchen",
                "light.state.v1",
                (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
                "reconcile",
                "fp-old",
            )
            owner.stage_targets((snapshot,))
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.settle(first, await host.wait(first))
            new_set = build_recovery_observation_set("new", (channel,))
            new_entries = prepare_critical_checkpoint_entries(new_set, {})
            owner.replace_observation_set(
                new_entries, {("light.a", "main"): ("fp-new", "reconcile")}
            )
            immediate = owner.dispatch_immediate(LATER)
            owner.settle(immediate, await host.wait(immediate))
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone() == (0,)
                assert connection.execute(
                    "SELECT generation_id FROM recovery_checkpoint_v2 WHERE slot = 1"
                ).fetchone() == ("new",)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_consecutive_cutovers_cannot_resurrect_an_invalidated_durable_target(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    try:
        async with host.exclusive():
            channel = RecoveryObservationMember("light.a/main", "actuator_channel")
            old_set = build_recovery_observation_set("old", (channel,))
            owner = RecoveryCheckpointOwner(host, old_set)
            owner.stage(prepare_critical_checkpoint_entries(old_set, {}))
            snapshot = RecoveryTargetSnapshot(
                "light.a",
                "main",
                "light.kitchen",
                "light.state.v1",
                (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
                "reconcile",
                "fp-old",
            )
            owner.stage_targets((snapshot,))
            first = owner.dispatch_tick(WHEN)
            assert first is not None
            owner.settle(first, await host.wait(first))
            for generation, fingerprint in (("changed", "fp-new"), ("reverted", "fp-old")):
                observation_set = build_recovery_observation_set(generation, (channel,))
                owner.replace_observation_set(
                    prepare_critical_checkpoint_entries(observation_set, {}),
                    {("light.a", "main"): (fingerprint, "reconcile")},
                )
            immediate = owner.dispatch_immediate(LATER)
            owner.settle(immediate, await host.wait(immediate))
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12, deadline=None)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=8), min_size=1, max_size=20))
async def test_staging_is_memory_only_and_last_value_wins_before_dispatch(values):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "checkpoint.db"
        host = await prepared_host(path)
        try:
            async with host.exclusive():
                owner = RecoveryCheckpointOwner(
                    host, make_prepared(("light.hall",), {}).observation_set
                )
                for value in values:
                    owner.stage(entries(value))
                assert stored_state(path) is None
                attempt = owner.dispatch_tick(WHEN)
                assert attempt is not None
                owner.settle(attempt, await host.wait(attempt))
                assert stored_state(path) == entries(values[-1]).entries[0].envelope_bytes
        finally:
            await host.aclose()
