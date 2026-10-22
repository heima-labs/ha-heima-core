"""A4 startup owners require one validated C1 generation handoff."""

import pytest

from custom_components.heima.v3.adapters.ha.recovery_bootstrap import (
    compose_recovery_bootstrap,
)
from custom_components.heima.v3.adapters.ha.startup import RecoveryBootstrapSnapshot
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.payloads import freeze_persisted_projection
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.recovery_confirmation import RecoveryConfirmationOwner
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    RecoveryGenerationHandoff,
)
from custom_components.heima.v3.runtime.response_ingress import ResponseIngress
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    StoredCriticalCheckpointEntries,
)
from tests.v3.storage.test_recovery_checkpoint_owner import prepared_host
from tests.v3.storage.test_sqlite_recovery_confirmation import proposal
from tests.v3.storage.test_sqlite_recovery_targets import target

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
CHANNEL = RecoveryObservationMember("light.a/main", "actuator_channel")


@pytest.mark.asyncio
@pytest.mark.parametrize("matching_fingerprint", [False, True])
async def test_bootstrap_filters_targets_and_never_reauthorizes_old_requests(
    tmp_path, matching_fingerprint
):
    host = await prepared_host(tmp_path / "checkpoint.db")
    observation_set = build_recovery_observation_set("generation", (CHANNEL,))
    stored = StoredCriticalCheckpointEntries(
        WHEN, observation_set.generation_id, observation_set.fingerprint, ()
    )
    old_owner = RecoveryConfirmationOwner(run_id="old-run")
    old_request = old_owner.begin_outcome(
        proposal(), generation_fingerprint="generation", now=WHEN, monotonic_ns=0
    )
    assert old_request is not None
    snapshot = RecoveryBootstrapSnapshot(stored, (target(),), (old_request,))
    fingerprint = "fp-a" if matching_fingerprint else "fp-new"
    handoff = RecoveryGenerationHandoff(
        observation_set, ((("light.a", "main"), (fingerprint, "reconcile")),)
    )
    ingress = ResponseIngress(lambda _: None)
    try:
        owners = compose_recovery_bootstrap(
            snapshot, handoff, host, ingress, WHEN, run_id="new-run"
        )
        assert owners.cycle.observation_set == observation_set
        assert owners.targets.snapshot() == ((target(),) if matching_fingerprint else ())
        assert owners.checkpoint.dirty == (not matching_fingerprint)
        assert owners.confirmation.open_requests() == ()
        assert owners.confirmation.checkpoint_records() == (old_request,)
        assert owners.confirmation_checkpoint.checkpoint is owners.checkpoint
        pending = owners.confirmation.begin_restart_invalidation(now=WHEN)
        assert pending is not None and pending.request.state == "invalidated"
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_bootstrap_reconstructs_matching_critical_baseline_without_dirty_write(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    member = RecoveryObservationMember("sensor.power", "power_evidence")
    observation_set = build_recovery_observation_set("generation", (member,))
    stored = StoredCriticalCheckpointEntries(
        WHEN,
        observation_set.generation_id,
        observation_set.fingerprint,
        ((member, freeze_persisted_projection({"state": True})),),
    )
    handoff = RecoveryGenerationHandoff(observation_set, ())
    try:
        owners = compose_recovery_bootstrap(
            RecoveryBootstrapSnapshot(stored, (), ()),
            handoff,
            host,
            ResponseIngress(lambda _: None),
            WHEN,
            run_id="new-run",
        )
        assert not owners.checkpoint.dirty
        assert owners.checkpoint.dispatch_tick(WHEN) is None
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_bootstrap_rejects_stale_critical_baseline_but_marks_checkpoint_dirty(tmp_path):
    host = await prepared_host(tmp_path / "checkpoint.db")
    old_set = build_recovery_observation_set("old", (CHANNEL,))
    new_set = build_recovery_observation_set("new", (CHANNEL,))
    stored = StoredCriticalCheckpointEntries(WHEN, old_set.generation_id, old_set.fingerprint, ())
    try:
        owners = compose_recovery_bootstrap(
            RecoveryBootstrapSnapshot(stored, (), ()),
            RecoveryGenerationHandoff(new_set, ((("light.a", "main"), ("fp-a", "reconcile")),)),
            host,
            ResponseIngress(lambda _: None),
            WHEN,
            run_id="new-run",
        )
        assert owners.checkpoint.dirty
        assert owners.cycle.observation_set == new_set
    finally:
        await host.aclose()
