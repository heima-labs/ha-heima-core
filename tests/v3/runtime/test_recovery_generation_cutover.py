"""A4/C1 committed-generation Recovery handoff across its three owners."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.runtime.recovery_cycle_owner import RecoveryCycleOwner
from custom_components.heima.v3.runtime.recovery_generation_cutover import (
    RecoveryGenerationCutover,
)
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    ResolvedRecoveryChannel,
    compose_recovery_generation_handoff,
)
from custom_components.heima.v3.runtime.recovery_targets import RecoveryTargets
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    prepare_critical_checkpoint_entries,
)
from tests.v3.storage.test_recovery_checkpoint_owner import prepared_host
from tests.v3.support.sensor_staging import stage as _stage

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:00.000001+00:00")


def target():
    return RecoveryTargetSnapshot(
        "light.a",
        "main",
        "light.kitchen",
        "light.state.v1",
        (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
        "reconcile",
        "fp-old",
    )


def handoff(generation, fingerprint):
    return compose_recovery_generation_handoff(
        generation,
        _stage(),
        (ResolvedRecoveryChannel("light.a", "main", "reconcile", fingerprint),),
    )


@pytest.mark.asyncio
@settings(max_examples=6, deadline=None)
@given(st.booleans())
async def test_cutover_pushes_same_set_and_filters_targets_by_fingerprint(same):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "checkpoint.db"
        host = await prepared_host(path)
        try:
            old = handoff("old", "fp-old")
            cycle = RecoveryCycleOwner(old.observation_set, None, WHEN, run_id="run-a")
            targets = RecoveryTargets((target(),))
            checkpoint = RecoveryCheckpointOwner(host, old.observation_set)
            old_entry = prepare_critical_checkpoint_entries(old.observation_set, {})
            checkpoint.stage(old_entry)
            checkpoint.stage_targets(targets.snapshot())
            async with host.exclusive():
                first = checkpoint.dispatch_immediate(WHEN)
                checkpoint.settle(first, await host.wait(first))
            new = handoff("new", "fp-old" if same else "fp-new")
            new_entry = prepare_critical_checkpoint_entries(new.observation_set, {})
            RecoveryGenerationCutover(cycle, targets, checkpoint).apply(new, new_entry, None)
            assert cycle.observation_set is new.observation_set
            assert checkpoint.observation_set is new.observation_set
            assert len(targets.snapshot()) == int(same)
            async with host.exclusive():
                second = checkpoint.dispatch_tick(LATER)
                assert second is not None
                checkpoint.settle(second, await host.wait(second))
            with sqlite3.connect(path) as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
                ).fetchone()[0]
            assert count == int(same)
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_unsettled_write_rejects_cutover_without_changing_any_owner(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    try:
        old = handoff("old", "fp-old")
        cycle = RecoveryCycleOwner(old.observation_set, None, WHEN, run_id="run-a")
        targets = RecoveryTargets((target(),))
        checkpoint = RecoveryCheckpointOwner(host, old.observation_set)
        checkpoint.stage(prepare_critical_checkpoint_entries(old.observation_set, {}))
        async with host.exclusive():
            attempt = checkpoint.dispatch_immediate(WHEN)
            new = handoff("new", "fp-new")
            with pytest.raises(RuntimeError, match="Settle the prior checkpoint"):
                RecoveryGenerationCutover(cycle, targets, checkpoint).apply(
                    new, prepare_critical_checkpoint_entries(new.observation_set, {}), None
                )
            assert cycle.observation_set is old.observation_set
            assert checkpoint.observation_set is old.observation_set
            assert targets.snapshot() == (target(),)
            checkpoint.settle(attempt, await host.wait(attempt))
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_mismatched_candidate_entries_reject_before_any_owner_changes(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    try:
        old = handoff("old", "fp-old")
        new = handoff("new", "fp-new")
        cycle = RecoveryCycleOwner(old.observation_set, None, WHEN, run_id="run-a")
        targets = RecoveryTargets((target(),))
        checkpoint = RecoveryCheckpointOwner(host, old.observation_set)
        with pytest.raises(ValueError, match="differ from the C1 set"):
            RecoveryGenerationCutover(cycle, targets, checkpoint).apply(
                new, prepare_critical_checkpoint_entries(old.observation_set, {}), None
            )
        assert cycle.observation_set is old.observation_set
        assert checkpoint.observation_set is old.observation_set
        assert targets.snapshot() == (target(),)
    finally:
        await host.aclose()
