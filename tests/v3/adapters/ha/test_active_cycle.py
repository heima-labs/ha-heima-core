"""The I1 motion binding reaches the production cycle and durable batch."""

import asyncio
import json
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from sqlite3 import connect
from threading import Event
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha import active_cycle
from custom_components.heima.v3.adapters.ha.active_cycle import (
    HAActiveCycle,
)
from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.deadlines import Unrepresentable
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import (
    EvidenceInstant,
    format_instant,
)
from custom_components.heima.v3.contracts.location import (
    Location,
    location_from_key_json,
)
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.contracts.timing import AtJob, Window
from custom_components.heima.v3.runtime.active_cycle_configuration import (
    build_active_cycle_configuration,
    terminal_loss_binding,
)
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.clock import ClockComparison
from custom_components.heima.v3.runtime.event_claim_admission import ProducerDiagnosticLedger
from custom_components.heima.v3.runtime.fusion_stability import FusionDeadline
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
)
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.persistence_health import DurableWriteOutcome
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.queue_loss import GLOBAL_LOSS_RESERVE_BYTES
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityRequest,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.registry_impact import plan_layer2_cutover
from custom_components.heima.v3.runtime.retry_queue_policy import queued_fact_bytes
from custom_components.heima.v3.runtime.semantic_casa_transition_cycle import (
    CasaTransitionEpisodeOwner,
)
from custom_components.heima.v3.runtime.sensor_assessment import AssessedSensorReading
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from custom_components.heima.v3.runtime.timing_clock import ClockSample
from custom_components.heima.v3.storage.active_cycle_queue_owner import (
    ActiveCycleQueueOwner,
)
from custom_components.heima.v3.storage.metadata_retention import ProcessMetadataStep
from custom_components.heima.v3.storage.read_latest_state_headers import (
    read_latest_state_headers,
)
from custom_components.heima.v3.storage.retention_steps import (
    CountRetentionStep,
    MeasureRetentionFootprint,
)
from custom_components.heima.v3.storage.sqlite_clock_gaps import ClockGapBoundaryWrite
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkWrite,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    GlobalEpochClosureWrite,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import (
    QueueAttemptBatchWrite,
    QueueBatchRetentionResult,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import LossBindingWrite
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    prepare_recovery_target_checkpoint,
)
from custom_components.heima.v3.storage.writer_host import TransactionResult
from tests.v3.support.active_cycle_writer import drain, run_cycle, settle_writes
from tests.v3.support.first_start_builders import (
    decode_first_start_with_rooms,
    make_change_set,
    physical_room_and_casa_change_set,
    physical_room_change_set,
    sample_states,
    stage_first_start_change_set,
)
from tests.v3.support.no_bus_control import NoBusControlIngress
from tests.v3.support.successor_builders import successor_edit


@pytest.mark.asyncio
@pytest.mark.parametrize("close_before_start", [False, True])
async def test_cycle_waits_for_ha_start_or_closes_cleanly(
    tmp_path, close_before_start, monkeypatch
):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STARTED = "homeassistant_started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)
    runtime = await start_ha_runtime(tmp_path / "cycle-start.sqlite3")
    states = sample_states()
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="cycle-start-install",
        change_set_fingerprint="cycle-start-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    unsubscribe_started = Mock()
    bus = SimpleNamespace(async_listen_once=Mock(return_value=unsubscribe_started))
    hass = SimpleNamespace(
        states=states, loop=asyncio.get_running_loop(), is_running=False, bus=bus
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    owner.run_once = AsyncMock()
    try:
        owner.request_cycle()
        await owner._task
        assert owner._pending
        assert not owner._blocked
        owner.run_once.assert_not_awaited()
        bus.async_listen_once.assert_called_once()
        assert bus.async_listen_once.call_args.args[0] == "homeassistant_started"
        owner.request_cycle()
        await owner._task
        bus.async_listen_once.assert_called_once()

        if close_before_start:
            deadline = FusionDeadline("dwell", 1.0, 1, "generation")
            owner._request_deadline("fusion", deadline)
            await owner._task
            owner.run_once.assert_awaited_once_with(deadline=("fusion", deadline))
            assert owner._pending
            bus.async_listen_once.assert_called_once()
            await owner.aclose()
            assert owner._task.done()
            unsubscribe_started.assert_called_once_with()
        else:
            hass.is_running = True
            bus.async_listen_once.call_args.args[1](None)
            await owner._task
            owner.run_once.assert_awaited_once_with(deadline=None)
            assert not owner._pending
            assert not owner._blocked
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_pending_write_and_memory_delivery_do_not_lose_fusion_deadline():
    owner = object.__new__(HAActiveCycle)
    owner._write_lock = asyncio.Lock()
    owner._hass = SimpleNamespace()
    owner._control = SimpleNamespace(resolve_actors=AsyncMock())
    owner._preview = SimpleNamespace(registry=SimpleNamespace(persons=()))
    owner._health_notifications = SimpleNamespace(memory_delivery_active=True)
    owner._pending_writes = [object()]
    owner._batch_retry_failed = False
    owner._writer_task = None
    observed = []

    async def run_locked(*, deadline):
        observed.append(deadline)

    owner._run_once_locked = run_locked
    owner._publish_health_diagnostics = lambda: None
    owner._resource_timing = None
    owner._timed_cycle_id = None
    deadline = ("fusion", FusionDeadline("dwell", 1.0, 1, "generation"))
    await run_cycle(owner, deadline=deadline)
    assert observed == [deadline]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("committed", "retry_failed", "notifications_present", "expected_delivery"),
    [
        (False, True, True, True),
        (True, True, True, False),
        (False, False, True, False),
        (False, True, False, False),
    ],
)
async def test_writer_coordinator_delivers_only_failed_uncommitted_batch(
    committed, retry_failed, notifications_present, expected_delivery
):
    owner = object.__new__(HAActiveCycle)
    owner._writer_requested = True
    owner._batch_retry_failed = retry_failed
    owner._blocked = False
    owner._closed = False
    owner._maintenance_suspended = False
    owner._retention_maintenance = SimpleNamespace(due=False)
    deliveries = []
    owner._health_notifications = (
        SimpleNamespace(deliver_uncommitted=lambda: deliveries.append(True))
        if notifications_present
        else None
    )
    owner._flush_pending_write = AsyncMock(return_value=committed)
    owner._publish_health_diagnostics = lambda: None

    await owner._drain_writer()

    assert deliveries == ([True] if expected_delivery else [])
    assert owner._writer_requested is False
    assert owner._blocked is False


@pytest.mark.asyncio
async def test_writer_coordinator_blocks_on_unexpected_failure():
    owner = object.__new__(HAActiveCycle)
    owner._writer_requested = True
    owner._blocked = False
    owner._closed = False
    owner._maintenance_suspended = False
    owner._retention_maintenance = SimpleNamespace(due=False)
    owner._flush_pending_write = AsyncMock(side_effect=RuntimeError("unexpected"))
    owner._publish_health_diagnostics = lambda: None

    await owner._drain_writer()

    assert owner._blocked is True
    assert owner._writer_requested is False


@pytest.mark.asyncio
@pytest.mark.spec("CA4-234/S3")
@pytest.mark.spec("CA4-234/S11")
@pytest.mark.spec("CA4-235/S8")
async def test_writer_alternates_pending_batches_and_maintenance_turns():
    owner = object.__new__(HAActiveCycle)
    owner._writer_requested = True
    owner._blocked = False
    owner._closed = False
    owner._maintenance_suspended = False
    owner._batch_retry_failed = False
    owner._health_notifications = None
    maintenance = SimpleNamespace(due=True, phase="process_metadata")
    owner._retention_maintenance = maintenance
    turns = []

    async def flush():
        turns.append("facts")
        if turns.count("facts") == 1:
            owner._writer_requested = True
        return True

    async def step():
        assert maintenance.phase == "process_metadata"
        turns.append("retention_maintenance")
        if turns.count("retention_maintenance") == 2:
            maintenance.due = False

    owner._flush_pending_write = flush
    owner._run_maintenance_turn = step
    owner._publish_health_diagnostics = lambda: None
    await owner._drain_writer()
    assert turns == ["facts", "retention_maintenance", "facts", "retention_maintenance"]


@pytest.mark.spec("CA4-234/S7")
@pytest.mark.spec("CA4-235/S3")
@pytest.mark.parametrize(
    ("kind", "outcome", "expected"),
    (
        ("notification_outbox", "committed", True),
        ("process_interruption", "committed", True),
        ("global_closure", "committed", True),
        ("clock_boundary", "committed", True),
        ("process_interruption", "failed", False),
        ("facts", "committed", False),
    ),
)
def test_committed_outbox_retirement_requests_retention_rearm(kind, outcome, expected):
    owner = object.__new__(HAActiveCycle)
    requested = []
    owner._hass = SimpleNamespace(loop=SimpleNamespace(call_soon=lambda _callback: None))
    owner._retention_maintenance = SimpleNamespace(request_arm=lambda: requested.append(True))
    owner._on_writer_outcome(DurableWriteOutcome(kind, outcome, outcome == "failed"))
    assert requested == ([True] if expected else [])


@pytest.mark.spec("CA4-235/S5")
def test_discarded_runtime_baseline_epoch_clears_recovery_state():
    owner = object.__new__(HAActiveCycle)
    owner._baseline_epoch_id = "old"
    owner._baseline_loss = object()
    owner._baseline_keys = ("key",)
    owner._seeded_keys = {"key"}
    owner._settle_discarded_baseline_epochs(("other",))
    assert owner.baseline_epoch_id == "old"
    owner._settle_discarded_baseline_epochs(("old",))
    assert owner.baseline_epoch_id is None
    assert owner._baseline_loss is None
    assert owner.recovery_key_counts == (0, 0)


@pytest.mark.asyncio
@pytest.mark.parametrize(("blocked", "closed"), [(True, False), (False, True)])
async def test_writer_runs_no_maintenance_when_blocked_or_closed(blocked, closed):
    owner = object.__new__(HAActiveCycle)
    owner._writer_requested = False
    owner._blocked = blocked
    owner._closed = closed
    owner._maintenance_suspended = False
    owner._retention_maintenance = SimpleNamespace(due=True)

    async def forbidden():
        raise AssertionError("maintenance ran")

    owner._run_maintenance_turn = forbidden
    await owner._drain_writer()


def _plan_layer2(active, candidate):
    return plan_layer2_cutover(
        active,
        candidate,
        previous_state_claims=active.producers.state_claims,
        candidate_state_claims=candidate.producers.state_claims,
    )


async def _commit_added_sensor(runtime):
    active = runtime.active_composition
    base = active.producers.manifest.composed_generation_id
    sensor = next(edit for edit in make_change_set()["edits"] if edit["object_kind"] == "sensor")
    payload = dict(sensor["payload"])
    payload.update(
        sensor_id="new_motion",
        fact_type="occupancy.evidence.motion.new_motion",
        correlation_group="pir-new",
    )
    payload["binding"] = {**payload["binding"], "entity_id": "binary_sensor.new_motion"}
    request = {
        "base_composed_generation_id": base,
        "edits": [{**sensor, "object_id": "new_motion", "payload": payload}],
    }
    decoded = decode_successor_change_set(request, active)
    preview = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        active=active,
        stored_layer5=active.records[3],
        base_composed_generation_id=base,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_successor(
        preview,
        base_composed_generation_id=base,
        actor_ref="admin",
        operation_id="add-new-motion",
        change_set_fingerprint=fingerprint_change_set(request),
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    return runtime.active_composition


@pytest.mark.asyncio
async def test_successor_commit_discards_incompatible_durable_recovery_target(tmp_path):
    path = tmp_path / "recovery-swap.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="recovery-swap-install",
            change_set_fingerprint="recovery-swap-install",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        target = RecoveryTargetSnapshot(
            "lamp",
            "main",
            "light.lamp",
            "light.state.v1",
            (
                RecoveryFacetBaseline(
                    "on",
                    "true",
                    EvidenceInstant("2026-11-06T12:00:00.000000+00:00"),
                    "direct",
                    None,
                    None,
                    "admin_command",
                ),
            ),
            "reconcile",
            "old-fingerprint",
        )
        host = runtime.writer_host

        def seed_target(connection):
            connection.execute(
                "INSERT INTO recovery_checkpoint_v2 VALUES (1, ?, ?, ?)",
                ("2026-11-06T12:00:00.000000+00:00", "old", "old"),
            ).close()
            connection.execute(
                "INSERT INTO recovery_checkpoint_targets_v1 VALUES (?, ?, ?)",
                (
                    "lamp",
                    "main",
                    prepare_recovery_target_checkpoint(target).envelope_bytes,
                ),
            ).close()
            return TransactionResult(None, True)

        async with host.exclusive():
            attempt = host.dispatch(
                "recovery_checkpoint",
                seed_target,
                write_pending=True,
            )
            completion = await host.wait(attempt)
            host.settle(attempt, completion, retained=False)
            assert completion.error is None
        await _commit_added_sensor(runtime)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM recovery_checkpoint_targets_v1"
            ).fetchone() == (0,)
    finally:
        await runtime.aclose()


def _replacement_preview(active, kind, changes):
    original = make_change_set()
    object_id = "motion" if kind == "sensor" else "lamp"
    previous = getattr(active.registry, "sensors" if kind == "sensor" else "actuators").by_id[
        object_id
    ]
    payload = dict(
        next(item["payload"] for item in original["edits"] if item["object_kind"] == kind)
    )
    payload.update(changes)
    request = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": [successor_edit(kind, object_id, previous, "replace", payload)],
    }
    decoded = decode_successor_change_set(request, active)
    return stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        active=active,
        stored_layer5=active.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )


def _recorded_facts(path):
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT cycle_id, fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
        ).fetchall()
    return [(cycle, json.loads(data)["fact"]) for cycle, data in rows]


def test_every_active_loss_stream_ref_uses_its_exact_stream_identity():
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    )
    bindings = build_active_cycle_configuration(preview).bindings
    assert len({binding.stream_ref for binding in bindings}) == len(bindings)
    for binding in bindings:
        digest = sha256(
            canonical_json_bytes([binding.kind, binding.fact_type, binding.where.key])
        ).hexdigest()
        assert binding.stream_ref == binding.kind + "." + digest
    assert build_active_cycle_configuration(preview).bindings == bindings


def test_recovery_key_counts_follow_seeded_baseline_keys():
    owner = object.__new__(HAActiveCycle)
    first = state_identity_key("room.signal", Location("room", room_id="lab"))
    second = state_identity_key("room.signal", Location("room", room_id="hall"))
    owner._baseline_keys = (first, second)
    owner._baseline_loss = object()
    owner._seeded_keys = {first}
    assert owner.recovery_key_counts == (1, 1)
    owner._seeded_keys.add(second)
    assert owner.recovery_key_counts == (0, 2)


@pytest.mark.parametrize(
    "fact_type",
    [
        "occupancy.motion",
        "occupancy.direct",
        "occupancy.room",
        "actuator.channel_state.a",
        "presence.household",
        "reaction.decision.a",
    ],
)
def test_terminal_binding_uses_only_stream_identity(fact_type):
    key = state_identity_key(fact_type, Location("casa"))
    digest = sha256(canonical_json_bytes(["state", fact_type, key.where.key])).hexdigest()
    assert terminal_loss_binding(key).stream_ref == "state." + digest


def test_terminal_binding_accepts_an_unregistered_fact_type():
    key = state_identity_key("unknown.state", Location("casa"))
    binding = terminal_loss_binding(key)
    assert (
        binding.stream_ref
        == "state."
        + sha256(canonical_json_bytes(["state", key.fact_type, key.where.key])).hexdigest()
    )


@pytest.mark.asyncio
async def test_first_tracked_person_keeps_presence_stream_ref_across_swap_and_restart(
    tmp_path,
):
    path = tmp_path / "presence-producer-swap.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="presence-install",
        change_set_fingerprint="presence-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    active = runtime.active_composition
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, active, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        old_ref = next(
            binding.stream_ref
            for binding in owner._bindings
            if binding.fact_type == "presence.household"
        )
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "person",
                    "object_id": "p",
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": {
                        "ha_person_id": "p",
                        "household_role": "resident",
                        "ha_user_id": "u",
                    },
                }
            ],
        }
        decoded = decode_successor_change_set(request, active)
        successor = stage_change_set_preview(
            stage_change_set(
                decoded,
                RegistryHASnapshot(
                    {},
                    (HAPersonSource("p", "person.p", 1),),
                    frozenset({"u"}),
                    frozenset(),
                    {"light.lamp": "Lamp"},
                ),
            ),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=request["base_composed_generation_id"],
            labels=reaction_descriptor_labels(),
        )
        await runtime.commit_successor(
            successor,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="presence-add-person",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=successor.impact.fingerprint,
        )
        owner._swap_composition(
            successor,
            plan_layer2_cutover(
                active.registry,
                successor.registry,
                previous_state_claims=active.producers.composition.state_claims,
                candidate_state_claims=successor.producers.composition.state_claims,
            ),
            None,
        )
        new_ref = next(
            binding.stream_ref
            for binding in owner._bindings
            if binding.fact_type == "presence.household"
        )
        assert new_ref == old_ref
        await run_cycle(owner)
    finally:
        await owner.aclose()
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        new_owner = HAActiveCycle(hass, restarted, successor, control=NoBusControlIngress())
        try:
            assert (
                next(
                    binding.stream_ref
                    for binding in new_owner._bindings
                    if binding.fact_type == "presence.household"
                )
                == old_ref
            )
            await run_cycle(new_owner)
            with connect(path) as connection:
                assert connection.execute(
                    "SELECT stream_ref FROM loss_stream_bindings_v1 "
                    "WHERE kind='state' AND fact_type='presence.household'"
                ).fetchall() == [(old_ref,)]
        finally:
            await new_owner.aclose()
    finally:
        await restarted.aclose()


async def _commit_terminal_successor(runtime, edits, operation_id):
    active = runtime.active_composition
    base = active.producers.manifest.composed_generation_id
    request = {"base_composed_generation_id": base, "edits": edits}
    decoded = decode_successor_change_set(request, active)
    preview = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        active=active,
        stored_layer5=active.records[3],
        base_composed_generation_id=base,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_successor(
        preview,
        base_composed_generation_id=base,
        actor_ref="admin",
        operation_id=operation_id,
        change_set_fingerprint=fingerprint_change_set(request),
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    return runtime.active_composition


@pytest.mark.asyncio
@pytest.mark.spec("CA4-186/S1")
@pytest.mark.spec("CA4-186/S3")
@pytest.mark.spec("CA4-186/S5")
async def test_removed_sensor_and_actuator_channels_write_one_predecessor_terminal(
    tmp_path,
):
    path = tmp_path / "terminals.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="terminal-install",
        change_set_fingerprint="terminal-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, first, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        sensor = first.registry.sensors.by_id["motion"]
        actuator = first.registry.actuators.by_id["lamp"]
        successor = await _commit_terminal_successor(
            runtime,
            [
                successor_edit("actuator", "lamp", actuator, "remove", None),
                successor_edit("sensor", "motion", sensor, "remove", None),
            ],
            "terminal-remove",
        )
        plan = _plan_layer2(first.registry, successor.registry)
        assert state_identity_key(sensor.fact_type, sensor.where) in plan.terminal_unavailable_keys
        assert "lamp" in plan.changed_actuators
        assert all(key.fact_type != "presence.household" for key in plan.terminal_unavailable_keys)
        assert any(
            key.fact_type.startswith("actuator.channel_state.")
            for key in plan.terminal_unavailable_keys
        )
        owner._swap_composition(successor, plan, None)
        await run_cycle(owner)
        after = _recorded_facts(path)
        for key in plan.terminal_unavailable_keys:
            matches = [
                fact
                for _, fact in after
                if fact["fact_type"] == key.fact_type
                and fact["where"]["scope"] == key.where.scope
                and fact["how"]["available"] is False
            ]
            assert len(matches) == 1
            assert matches[0]["how"]["source"]["configuration_fingerprint"] == (
                first.producers.source_for_claim(key).configuration_fingerprint
            )
        await run_cycle(owner)
        assert _recorded_facts(path) == after
        owner._swap_composition(
            successor, _plan_layer2(successor.registry, successor.registry), None
        )
        await run_cycle(owner)
        assert _recorded_facts(path) == after
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-186/S2")
async def test_relocated_sensor_uses_new_stream_and_terminals_old_address(tmp_path):
    path = tmp_path / "relocation.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="relocation-install",
        change_set_fingerprint="relocation-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        first,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        original = next(
            item["payload"]
            for item in make_change_set()["edits"]
            if item["object_kind"] == "sensor"
        )
        successor = await _commit_terminal_successor(
            runtime,
            [
                successor_edit(
                    "sensor",
                    "motion",
                    first.registry.sensors.by_id["motion"],
                    "replace",
                    {
                        **original,
                        "where": {
                            "scope": "casa",
                            "room_id": None,
                            "zone_id": None,
                            "room_ids": None,
                        },
                    },
                )
            ],
            "relocation-move",
        )
        old_binding = next(
            binding
            for binding in owner._bindings
            if binding.fact_type == "occupancy.evidence.motion.motion"
        )
        plan = _plan_layer2(first.registry, successor.registry)
        assert state_identity_key(old_binding.fact_type, Location("casa")) not in (
            plan.terminal_unavailable_keys
        )
        owner._swap_composition(successor, plan, None)
        new_binding = next(
            binding
            for binding in owner._bindings
            if binding.fact_type == old_binding.fact_type and binding.where.scope == "casa"
        )
        assert old_binding.stream_ref != new_binding.stream_ref
        await run_cycle(owner)
        facts = [
            fact
            for _, fact in _recorded_facts(path)
            if fact["fact_type"] == "occupancy.evidence.motion.motion"
        ]
        assert any(
            fact["where"]["scope"] == "room" and not fact["how"]["available"] for fact in facts
        )
        assert any(fact["where"]["scope"] == "casa" and fact["how"]["available"] for fact in facts)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.spec("CA4-186/S4")
def test_removed_state_resolver_claim_uses_predecessor_source():
    old = stage_change_set_preview(
        stage_first_start_change_set(
            physical_room_change_set(), area_names={}, states=sample_states()
        ),
        labels=reaction_descriptor_labels(),
    )
    without_evidence = make_change_set()
    source = next(edit for edit in without_evidence["edits"] if edit["object_kind"] == "sensor")
    source["payload"].update(
        fact_type="lab.motion",
        physical_evidence_admission=None,
        physical_evidence_vacancy=None,
        correlation_group=None,
    )
    new = stage_change_set_preview(
        stage_first_start_change_set(without_evidence, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    )
    resolver = next(claim for claim in old.semantic.state_claims if claim.where.scope == "room")
    key = state_identity_key(resolver.fact_type, resolver.where)
    plan = plan_layer2_cutover(
        old.registry,
        new.registry,
        previous_state_claims=old.producers.composition.state_claims,
        candidate_state_claims=new.producers.composition.state_claims,
    )
    assert key in plan.terminal_unavailable_keys
    source = old.producers.source_for_claim(key)
    coordinator = StateAcceptanceCoordinator(lambda: new.producers, lambda _errors: None)
    cycle = coordinator.begin_cycle(format_instant(datetime.now(UTC)), "resolver-terminal")
    terminal = coordinator.accept_terminal(
        cycle,
        key,
        FactSource(
            source.kind,
            source.source_id,
            source.source_type,
            source.configuration_fingerprint,
            source.route_fingerprint,
            source.actor_type,
            "previous-cycle",
        ),
    )
    assert terminal.fact.how.available is False
    assert terminal.fact.how.source.source_id == source.source_id
    assert terminal.fact.how.source.configuration_fingerprint == source.configuration_fingerprint
    assert terminal.fact.how.source.correlation_id == "resolver-terminal"
    coordinator.end_cycle(cycle)
    repeat = coordinator.begin_cycle(
        format_instant(datetime.now(UTC) + timedelta(seconds=1)),
        "resolver-terminal-again",
    )
    again = coordinator.accept_terminal(repeat, key, terminal.fact.how.source)
    assert again.order.cycle_id == terminal.order.cycle_id + 1
    retained = plan_layer2_cutover(
        old.registry,
        old.registry,
        previous_state_claims=old.producers.composition.state_claims,
        candidate_state_claims=old.producers.composition.state_claims,
    )
    assert key not in retained.terminal_unavailable_keys


@pytest.mark.asyncio
async def test_removed_fusion_terminal_keeps_last_route_and_predecessor_fingerprint(
    tmp_path,
):
    path = tmp_path / "fusion-terminal.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "terminal_fusion",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    decoded = replace(decoded, definitions=replace(decoded.definitions, fusions=(rule,)))
    first = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="fusion-terminal-install",
        change_set_fingerprint="fusion-terminal-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        first,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        key = state_identity_key(rule.produces, rule.where)
        prior = owner._coordinator.current(key)
        assert prior is not None
        assert prior.fact.how.source.route_fingerprint is not None
        successor = await _commit_terminal_successor(
            runtime,
            [successor_edit("fusion_rule", rule.fusion_id, rule, "remove", None)],
            "fusion-terminal-remove",
        )
        plan = _plan_layer2(first.registry, successor.registry)
        owner._swap_composition(successor, plan, None)
        await run_cycle(owner)
        terminal = owner._coordinator.current(key)
        assert terminal is not None
        assert terminal.fact.how.available is False
        assert terminal.fact.how.source.route_fingerprint == (
            prior.fact.how.source.route_fingerprint
        )
        assert terminal.fact.how.source.configuration_fingerprint == (
            first.producers.source_for_claim(key).configuration_fingerprint
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-187/S1")
@pytest.mark.spec("CA4-187/S2")
@pytest.mark.spec("CA4-187/S4")
@pytest.mark.spec("CA4-187/S5")
async def test_restart_reconciles_available_orphan_once(tmp_path):
    path = tmp_path / "bootstrap-orphan.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="orphan-install",
        change_set_fingerprint="orphan-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, first, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        sensor = first.registry.sensors.by_id["motion"]
        successor = await _commit_terminal_successor(
            runtime,
            [successor_edit("sensor", "motion", sensor, "remove", None)],
            "orphan-remove",
        )
    finally:
        await owner.aclose()
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        orphan_key = state_identity_key(sensor.fact_type, sensor.where)
        active_keys = {
            state_identity_key(claim.fact_type, claim.where)
            for claim in successor.producers.composition.state_claims
        }
        expected_orphans = {
            header.key
            for header in restarted.latest_state_headers
            if header.available and header.key not in active_keys
        }
        assert orphan_key in expected_orphans
        assert any(
            header.key == orphan_key and header.available
            for header in restarted.latest_state_headers
        )
        old_headers = {
            header.key: header
            for header in restarted.latest_state_headers
            if header.key in expected_orphans
        }

        def orphan_counts():
            facts = _recorded_facts(path)
            return {
                key: sum(
                    fact["fact_type"] == key.fact_type
                    and fact["where"]["scope"] == key.where.scope
                    and fact["where"]["room_id"] == key.where.room_id
                    and fact["where"]["zone_id"] == key.where.zone_id
                    for _, fact in facts
                )
                for key in expected_orphans
            }

        before_counts = orphan_counts()
        new_owner = HAActiveCycle(hass, restarted, successor, control=NoBusControlIngress())
        try:
            assert {item.key for item in new_owner._pending_terminals} == expected_orphans
            assert len(new_owner._pending_terminals) == len(expected_orphans)
            await run_cycle(
                new_owner,
                deadline=(
                    "unused",
                    FusionDeadline(
                        "dwell",
                        1.0,
                        1,
                        successor.producers.manifest.composed_generation_id,
                    ),
                ),
            )
            after_counts = orphan_counts()
            with connect(path) as connection:
                latest_headers = {
                    header.key: header for header in read_latest_state_headers(connection)
                }
            for key in expected_orphans:
                assert after_counts[key] == before_counts[key] + 1
                new = latest_headers[key]
                old = old_headers[key]
                assert new.available is False
                assert replace(new.source, correlation_id=old.source.correlation_id) == old.source
        finally:
            await new_owner.aclose()
    finally:
        await restarted.aclose()
    again = await start_ha_runtime(path)
    try:
        final_owner = HAActiveCycle(hass, again, successor, control=NoBusControlIngress())
        try:
            assert final_owner._pending_terminals == ()
            await run_cycle(final_owner)
            assert orphan_counts() == after_counts
        finally:
            await final_owner.aclose()
    finally:
        await again.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-187/S3")
async def test_bootstrap_terminals_code_invalidated_resolver_without_value_decoder(
    tmp_path,
):
    path = tmp_path / "invalidated-resolver.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="resolver-install",
        change_set_fingerprint="resolver-install",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    await runtime.aclose()
    old_source = FactSource(
        "semantic_resolver",
        "removed-kind",
        configuration_fingerprint="old-execution",
        correlation_id="old-cycle",
    )
    fact = build_house_fact(
        fact_type="occupancy.removed_kind",
        value={"old_schema_field": ["no-current-decoder"]},
        where=Location("casa"),
        when=format_instant(datetime.now(UTC) - timedelta(seconds=5)),
        source=old_source,
        confidence=1,
    ).fact
    with connect(path) as connection:
        connection.execute("BEGIN")
        LossBindingWrite((terminal_loss_binding(state_identity_key(fact.fact_type, fact.where)),))(
            connection
        )
        connection.execute(
            "INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)",
            ("old-run", 1, fact.when),
        )
        connection.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("old-run", 1, 1, "state", queued_fact_bytes(fact, AppendOrder(1, 1))),
        )
    restarted = await start_ha_runtime(path)
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        restarted,
        first,
        control=NoBusControlIngress(),
    )
    try:
        assert len(owner._pending_terminals) == 1
        await run_cycle(owner)
        terminal = [
            record for _, record in _recorded_facts(path) if record["fact_type"] == fact.fact_type
        ][-1]
        assert terminal["how"]["available"] is False
        assert terminal["how"]["source"]["source_id"] == "removed-kind"
        assert terminal["how"]["source"]["configuration_fingerprint"] == "old-execution"
    finally:
        await owner.aclose()
        await restarted.aclose()


def test_previous_keys_include_fusion_self_memory():
    where = Location("room", room_id="living")
    rule = FusionRule(
        "memory",
        (FactRef("occupancy.direct.motion", where, previous_cycle=True),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    config = SimpleNamespace(fusion_rules=(rule,), routine_plans=())
    assert HAActiveCycle._previous_keys(config) == (
        state_identity_key("occupancy.direct.motion", where),
    )


@pytest.mark.asyncio
async def test_composition_swap_keeps_owner_and_admits_new_sensor(tmp_path, monkeypatch, caplog):
    runtime = await start_ha_runtime(tmp_path / "swap.sqlite3")
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    new_state = SimpleNamespace(state="off", attributes={}, last_reported=datetime.now(UTC))
    old_get = states.get
    states.get = lambda entity_id: (
        new_state if entity_id == "binary_sensor.new_motion" else old_get(entity_id)
    )
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "swap_fusion",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    decoded = replace(decoded, definitions=replace(decoded.definitions, fusions=(rule,)))
    first = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="swap-install",
        change_set_fingerprint="swap-install-edit",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    subscriptions = []

    def track(_hass, entity_ids, _callback):
        subscription = {"entities": entity_ids, "closed": False}
        subscriptions.append(subscription)
        return lambda: subscription.update(closed=True)

    monkeypatch.setattr(
        active_cycle,
        "import_module",
        lambda name: (
            SimpleNamespace(async_track_state_change_event=track)
            if name == "homeassistant.helpers.event"
            else SimpleNamespace(callback=lambda handler: handler)
        ),
    )
    control = NoBusControlIngress()
    configured = []
    monkeypatch.setattr(
        control,
        "configure_entities",
        lambda entity_ids, callback: configured.append((entity_ids, callback)),
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=control,
    )
    try:
        owner.start()
        await drain(owner)
        motion_key = state_identity_key(
            "occupancy.evidence.motion.motion", Location("room", room_id="living")
        )
        motion_history = owner._buffer.records(motion_key)
        assert motion_history
        observing_since = owner._continuity._observing_since
        sentinel = AtJob(
            "swap-sentinel",
            "test",
            format_instant(datetime.now(UTC) + timedelta(hours=1)),
            "sentinel",
            "wall_clock",
        )
        owner._scheduler.register(sentinel, owner._clock.read_execution(), lambda _job: None)
        fusion_id = owner._preview.registry.fusions.rules[0].fusion_id
        old_fusion_job = AtJob(
            fusion_id,
            "layer2.fusion",
            format_instant(datetime.now(UTC) + timedelta(hours=1)),
            "fusion",
            "elapsed",
        )
        owner._scheduler.register(old_fusion_job, owner._clock.read_execution(), lambda _job: None)
        old_fusion = owner._fusion
        old_fusion_state = old_fusion.runtime_state["swap_fusion"]
        old_runner = owner._runner
        old_previous = owner._previous_cycle
        old_coordinator = owner._coordinator
        with connect(tmp_path / "swap.sqlite3") as connection:
            before = connection.execute(
                "SELECT run_id, MAX(cycle_id) FROM cycle_commit_markers_v1 GROUP BY run_id"
            ).fetchone()
        assert before is not None
        scheduler = owner._scheduler
        queue = owner._queue
        buffer = owner._buffer
        continuity = owner._continuity
        holds = owner._holds
        successor = await _commit_added_sensor(runtime)
        plan = _plan_layer2(owner._preview.registry, successor.registry)
        activations = []
        original_activate = old_previous.activate

        def observed_activate(declared, impacted):
            activations.append((declared, impacted))
            original_activate(declared, impacted)

        monkeypatch.setattr(old_previous, "activate", observed_activate)
        original_cutover = active_cycle.apply_fusion_stability_cutover
        unrepresentable = Unrepresentable(format_instant(datetime.now(UTC)), Window(1.0))

        def observed_cutover(*args, **kwargs):
            result = original_cutover(*args, **kwargs)
            return replace(result, unrepresentable=(("swap_fusion", unrepresentable),))

        monkeypatch.setattr(active_cycle, "apply_fusion_stability_cutover", observed_cutover)
        swapped = []
        cycle_deadlines = []
        original_run_once = owner.run_once

        async def observed_run_once(*, deadline=None):
            cycle_deadlines.append(deadline)
            await original_run_once(deadline=deadline)

        monkeypatch.setattr(owner, "run_once", observed_run_once)
        await owner._write_lock.acquire()
        owner._deadlines.append((fusion_id, object()))
        owner._task = asyncio.create_task(owner._drain())
        await asyncio.sleep(0)
        owner.set_pending_composition(
            successor,
            lambda: swapped.append(
                (
                    owner._preview,
                    owner._active_generation,
                    owner._fusion,
                    len(cycle_deadlines),
                    owner._fusion.runtime_state.get("swap_fusion"),
                )
            ),
        )
        owner._write_lock.release()
        await drain(owner)
        assert owner._preview is successor
        assert cycle_deadlines and cycle_deadlines[0] is None
        assert swapped == [
            (
                successor,
                successor,
                owner._fusion,
                0,
                replace(
                    old_fusion_state,
                    generation_id=successor.producers.manifest.composed_generation_id,
                ),
            )
        ]
        assert owner._fusion is not old_fusion
        assert owner._fusion.runtime_state["swap_fusion"].generation_id == (
            successor.producers.manifest.composed_generation_id
        )
        assert owner._runner is old_runner
        assert owner._runner._previous is old_previous
        assert owner._previous_cycle is old_previous
        assert activations == [
            (
                owner._previous_keys(build_active_cycle_configuration(successor)),
                plan.invalidated_previous_keys,
            )
        ]
        assert "cutover.unrepresentable" in caplog.text
        assert str(unrepresentable) in caplog.text
        assert owner._runner._clock is old_runner._clock
        assert owner._coordinator is old_coordinator
        assert old_fusion_job not in owner._scheduler.pending_jobs
        with connect(tmp_path / "swap.sqlite3") as connection:
            after = connection.execute(
                "SELECT run_id, MAX(cycle_id) FROM cycle_commit_markers_v1 GROUP BY run_id"
            ).fetchone()
        assert after is not None and after[0] == before[0] and after[1] > before[1]
        assert configured[-1] == (frozenset({"light.lamp"}), owner.request_cycle)
        assert len(configured) == 2
        assert owner._scheduler is scheduler
        assert sentinel in owner._scheduler.pending_jobs
        assert owner._buffer.records(motion_key)[: len(motion_history)] == motion_history
        assert owner._continuity._observing_since == observing_since
        assert (owner._queue, owner._buffer, owner._continuity, owner._holds) == (
            queue,
            buffer,
            continuity,
            holds,
        )
        assert {sensor.sensor_id for sensor in owner._inventory.sensors} == {
            "motion",
            "new_motion",
        }
        assert subscriptions[0]["closed"]
        assert subscriptions[-1]["entities"] == (
            "binary_sensor.motion",
            "binary_sensor.new_motion",
            "light.lamp",
        )
        new_state.state = "on"
        new_state.last_reported = datetime.now(UTC)
        owner.request_cycle()
        await drain(owner)
        with connect(tmp_path / "swap.sqlite3") as connection:
            facts = [
                json.loads(row[0])["fact"]
                for row in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            ]
        assert any(
            fact["fact_type"] == "occupancy.evidence.motion.new_motion" and fact["value"] is True
            for fact in facts
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_swap_force_writes_sensor_and_transitive_fusion_once(tmp_path, monkeypatch):
    path = tmp_path / "force-fusion.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "swap_fusion",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    decoded = replace(decoded, definitions=replace(decoded.definitions, fusions=(rule,)))
    preview = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
        ),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="force-fusion-install",
        change_set_fingerprint="force-fusion-install",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        successor = _replacement_preview(
            owner._preview, "sensor", {"correlation_group": "pir-updated"}
        )
        plan = _plan_layer2(owner._preview.registry, successor.registry)
        assert state_identity_key(rule.produces, rule.where) in plan.force_rewrite_keys
        owner._swap_composition(successor, plan, None)
        calls = []
        original_run = owner._fusion.run

        def observed_run(*args, **kwargs):
            calls.append(kwargs["force_reassert"])
            return original_run(*args, **kwargs)

        monkeypatch.setattr(owner._fusion, "run", observed_run)
        await run_cycle(owner)
        await run_cycle(owner)
        assert calls == [
            frozenset({"swap_fusion", "room_occupancy.living", "casa_occupancy"}),
            frozenset(),
        ]
        facts = _recorded_facts(path)
        assert (
            sum(fact["fact_type"].startswith("actuator.channel_state.") for _, fact in facts) == 1
        )
        for fact_type, source_id in (
            ("occupancy.evidence.motion.motion", "motion"),
            ("occupancy.direct.motion", "swap_fusion"),
        ):
            selected = [(cycle, fact) for cycle, fact in facts if fact["fact_type"] == fact_type]
            assert len(selected) == 2
            assert selected[0][0] != selected[1][0]
            assert selected[0][1]["value"] == selected[1][1]["value"]
            assert all(fact["how"]["source"]["source_id"] == source_id for _, fact in selected)
            fingerprints = [
                fact["how"]["source"]["configuration_fingerprint"] for _, fact in selected
            ]
            assert (fingerprints[0] != fingerprints[1]) is (source_id == "motion")
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("edge_at_swap", [False, True])
async def test_swap_reasserts_changed_actuator_channel_once(tmp_path, edge_at_swap):
    path = tmp_path / "force-channel.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="force-channel-install",
        change_set_fingerprint="force-channel-install",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        successor = _replacement_preview(
            owner._preview, "actuator", {"hold_duration": {"seconds": 60}}
        )
        assert (
            owner._preview.registry.actuators.semantic_fingerprints["lamp"]
            != successor.registry.actuators.semantic_fingerprints["lamp"]
        )
        if edge_at_swap:
            states.get("light.lamp").state = "on"
        plan = _plan_layer2(owner._preview.registry, successor.registry)
        owner._swap_composition(successor, plan, None)
        await run_cycle(owner)
        await run_cycle(owner)
        channel = [
            (cycle, fact)
            for cycle, fact in _recorded_facts(path)
            if fact["fact_type"].startswith("actuator.channel_state.")
        ]
        assert len(channel) == 2
        assert channel[0][0] != channel[1][0]
        assert (channel[0][1]["value"] == channel[1][1]["value"]) is (not edge_at_swap)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_untracked_presence_writes_at_activation_and_restart(tmp_path, caplog):
    path = tmp_path / "presence.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="presence-install",
        change_set_fingerprint="presence-install",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        first = [
            fact for _, fact in _recorded_facts(path) if fact["fact_type"] == "presence.household"
        ]
        assert len(first) == 1
        fact = first[0]
        assert fact["how"]["available"] is False
        assert fact["how"]["source"]["source_id"] == "layer2.presence_household.untracked"
        assert fact["how"]["source"]["actor_type"] == "heima"
        sensor = next(
            fact
            for _, fact in _recorded_facts(path)
            if fact["fact_type"] == "occupancy.evidence.motion.motion"
        )
        assert fact["how"]["source"]["correlation_id"] == sensor["how"]["source"]["correlation_id"]
        await run_cycle(owner)
        await run_cycle(owner)
        assert (
            sum(fact["fact_type"] == "presence.household" for _, fact in _recorded_facts(path)) == 1
        )
        assert caplog.text.count("no_tracked_resident") == 1
        assert "no_tracked_resident ()" in caplog.text
    finally:
        await owner.aclose()
    restarted = HAActiveCycle(
        hass, runtime, runtime.active_composition, control=NoBusControlIngress()
    )
    try:
        await run_cycle(restarted)
        assert (
            sum(fact["fact_type"] == "presence.household" for _, fact in _recorded_facts(path)) == 2
        )
        assert caplog.text.count("no_tracked_resident") == 2
    finally:
        await restarted.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_queued_deadline_popped_before_swap_is_not_delivered(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "popped-deadline.sqlite3")
    states = sample_states()
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="popped-deadline-install",
        change_set_fingerprint="popped-deadline-edit",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    delivered = []
    original_run_once = owner.run_once

    async def observed_run_once(*, deadline=None):
        delivered.append(deadline)

    monkeypatch.setattr(owner, "run_once", observed_run_once)
    try:
        await owner._write_lock.acquire()
        owner._request_deadline("old", FusionDeadline("dwell", 1.0, 1, "old"))
        await asyncio.sleep(0)
        assert not owner._pending
        assert not owner._deadlines
        successor = await _commit_added_sensor(runtime)
        owner.set_pending_composition(successor)
        owner._write_lock.release()
        await drain(owner)
        assert owner._preview is successor
        assert delivered[0] is None
        assert not owner._blocked
        monkeypatch.setattr(owner, "run_once", original_run_once)
        owner._request_deadline(
            "old",
            FusionDeadline("dwell", 1.0, 1, first.producers.manifest.composed_generation_id),
        )
        await drain(owner)
        assert not owner._blocked
        assert not owner._deadlines
    finally:
        if owner._write_lock.locked():
            owner._write_lock.release()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_composition_swap_rebuilds_casa_episode_owner(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "casa-swap.sqlite3")
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(
            physical_room_and_casa_change_set(), area_names={}, states=states
        ),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="casa-swap-install",
        change_set_fingerprint="casa-swap-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        old_episodes = owner._casa_episodes
        assert old_episodes is not None
        resolver_id = next(iter(old_episodes._resolvers))
        old_episodes._last_available[resolver_id] = (
            "present",
            EvidenceInstant("2020-01-01T00:00:00.000000+00:00"),
        )
        old_episodes._gap.add(resolver_id)
        old_get = states.get
        states.get = lambda entity_id: (
            SimpleNamespace(state="off", attributes={}, last_reported=datetime.now(UTC))
            if entity_id == "binary_sensor.new_motion"
            else old_get(entity_id)
        )
        successor = await _commit_added_sensor(runtime)
        predecessor = owner._preview
        owner._swap_composition(
            successor,
            plan_layer2_cutover(
                predecessor.registry,
                successor.registry,
                previous_state_claims=predecessor.producers.composition.state_claims,
                candidate_state_claims=successor.producers.composition.state_claims,
            ),
            None,
        )
        assert owner._casa_episodes is not None
        assert owner._casa_episodes is not old_episodes
        assert owner._casa_episodes._resolvers == old_episodes._resolvers
        assert owner._casa_episodes._last_available == old_episodes._last_available
        assert owner._casa_episodes._gap == old_episodes._gap
        impacted = CasaTransitionEpisodeOwner(successor.semantic)
        impacted.retain_unimpacted(old_episodes)
        assert impacted._last_available == old_episodes._last_available
        assert impacted._gap == old_episodes._gap
        redefined = CasaTransitionEpisodeOwner(successor.semantic)
        redefined._resolvers[resolver_id] = replace(
            redefined._resolvers[resolver_id], execution_fingerprint="changed"
        )
        redefined.retain_unimpacted(old_episodes)
        assert redefined._last_available == {}
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_successor_commit_and_swap_wait_for_cycle_boundary(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "boundary.sqlite3")
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    first = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="boundary-install",
        change_set_fingerprint="boundary-install-edit",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    control = NoBusControlIngress()
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=control,
    )
    old_composition = owner._preview
    entered, release = asyncio.Event(), asyncio.Event()
    original_resolve = control.resolve_actors

    async def held_resolve(*args):
        entered.set()
        await release.wait()
        await original_resolve(*args)

    monkeypatch.setattr(control, "resolve_actors", held_resolve)
    seen = []
    original_run = owner._run_once_locked

    async def observed_run(*, deadline=None):
        seen.append(owner._preview)
        await original_run(deadline=deadline)

    monkeypatch.setattr(owner, "_run_once_locked", observed_run)
    try:
        old_cycle = asyncio.create_task(owner.run_once())
        await asyncio.wait_for(entered.wait(), 5)
        successor = await asyncio.wait_for(_commit_added_sensor(runtime), 5)
        assert not old_cycle.done()
        owner.set_pending_composition(successor)
        assert owner._preview is old_composition
        release.set()
        await asyncio.wait_for(old_cycle, 5)
        await asyncio.wait_for(owner._task, 5)
        await settle_writes(owner)
        assert seen == [old_composition, successor]
        assert not owner._blocked
    finally:
        release.set()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.spec("CA4-236/S1")
@pytest.mark.spec("CA4-236/S2")
@pytest.mark.spec("CA4-236/S3")
def test_clock_regression_records_one_event_per_comparison_without_health_change():
    owner = object.__new__(HAActiveCycle)
    owner._event_diagnostics = ProducerDiagnosticLedger()
    owner._gaps = SimpleNamespace(observe=lambda _comparison: None)
    instant = EvidenceInstant("2026-12-08T10:00:00.000000+00:00")
    later = EvidenceInstant("2026-12-08T10:00:01.000000+00:00")
    small = ClockComparison(
        instant, -500_000_000, None, detection_point="cycle_start", wall_behind_floor=True
    )
    owner._observe_clock(small)
    entry = owner.producer_diagnostics[0]
    assert (entry.producer_id, entry.code, entry.count, entry.last_at) == (
        "layer0.clock",
        "clock_regression",
        1,
        instant,
    )
    assert entry.offending_ref == "500000000ns:cycle_start:behind"
    backward = ClockComparison(later, -2_000_000_000, "backward", detection_point="periodic_check")
    for _ in range(3):
        owner._observe_clock(backward)
    entry = owner.producer_diagnostics[0]
    assert (entry.count, entry.last_at) == (4, later)
    assert entry.offending_ref == "2000000000ns:periodic_check:ahead"
    assert len(owner.producer_diagnostics) == 1


@pytest.mark.asyncio
async def test_active_owner_publishes_diagnostics_after_loop_turn():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    owner = object.__new__(HAActiveCycle)
    owner._hass = SimpleNamespace(data={"heima_health": health}, loop=asyncio.get_running_loop())
    owner._interruption_closed = False
    owner._baseline_loss = None
    owner._queue = SimpleNamespace(
        stream_losses=(),
        global_loss=None,
        closing_global_loss=None,
        pending_global_loss=None,
    )
    owner._gaps = SimpleNamespace(durabilities=())
    owner._retention_maintenance = SimpleNamespace(storage_pressure=False)
    owner._gap_retry_failed = False
    owner._batch_retry_failed = False
    owner._global_closure_failed = False
    owner._publish_health_diagnostics()
    assert health.state == "ok"
    await asyncio.sleep(0)
    assert health.state == "degraded"
    owner._interruption_closed = True
    owner._publish_health_diagnostics()
    await asyncio.sleep(0)
    assert health.state == "ok"


@pytest.mark.spec("CA4-236/S6")
@pytest.mark.asyncio
async def test_unseeded_baseline_does_not_keep_queue_overflow_active():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    owner = object.__new__(HAActiveCycle)
    owner._hass = SimpleNamespace(data={"heima_health": health}, loop=asyncio.get_running_loop())
    owner._interruption_closed = True
    owner._baseline_loss = object()
    owner._queue = SimpleNamespace(
        stream_losses=(),
        global_loss=None,
        closing_global_loss=None,
        pending_global_loss=None,
    )
    owner._gaps = SimpleNamespace(durabilities=())
    owner._retention_maintenance = SimpleNamespace(storage_pressure=False)
    owner._publish_health_diagnostics()
    await asyncio.sleep(0)
    assert health.degradation_codes == ()
    assert health.state == "ok"


async def _published_codes(health, **state):
    owner = object.__new__(HAActiveCycle)
    owner._hass = SimpleNamespace(data={"heima_health": health}, loop=asyncio.get_running_loop())
    owner._interruption_closed = state.get("interruption_closed", True)
    owner._queue = SimpleNamespace(
        stream_losses=state.get("stream_losses", ()),
        global_loss=state.get("global_loss"),
        closing_global_loss=state.get("closing_global_loss"),
        pending_global_loss=state.get("pending_global_loss"),
    )
    owner._gaps = SimpleNamespace(durabilities=state.get("gaps", ()))
    owner._retention_maintenance = SimpleNamespace(storage_pressure=False)
    owner._publish_health_diagnostics()
    await asyncio.sleep(0)
    return health.degradation_codes


def _healthy():
    health = HealthProjection()
    health.rebuild(manifest_active=True)
    return health


@pytest.mark.spec("CA4-236/S2")
@pytest.mark.spec("CA4-236/S3")
@pytest.mark.asyncio
async def test_clock_discontinuity_is_active_until_every_closing_receipt():
    health = _healthy()
    open_gap = SimpleNamespace(closing_receipt=None)
    closed_gap = SimpleNamespace(closing_receipt=object())
    gaps = (closed_gap, open_gap)
    assert await _published_codes(health, gaps=gaps) == ("clock_discontinuity",)
    assert health.state == "degraded"
    assert await _published_codes(health, gaps=(closed_gap, closed_gap)) == ()
    assert health.state == "ok"


@pytest.mark.spec("CA4-236/S4")
@pytest.mark.asyncio
async def test_process_interruption_is_active_until_closure_is_durable():
    health = _healthy()
    assert await _published_codes(health, interruption_closed=False) == ("process_interruption",)
    assert await _published_codes(health, interruption_closed=True) == ()


@pytest.mark.spec("CA4-236/S5")
@pytest.mark.asyncio
async def test_queue_overflow_follows_pending_stream_losses_and_global_epoch():
    health = _healthy()
    loss = object()
    assert await _published_codes(health, stream_losses=(loss,)) == ("queue_overflow",)
    assert await _published_codes(health, global_loss=loss) == ("queue_overflow",)
    assert await _published_codes(health, closing_global_loss=loss) == ("queue_overflow",)
    assert await _published_codes(health) == ()


@pytest.mark.spec("CA4-236/S7")
@pytest.mark.spec("CA4-236/S8")
@pytest.mark.parametrize("kind", ["clock_boundary", "continuity_watermark", "global_closure"])
@pytest.mark.asyncio
async def test_failed_continuity_metadata_write_is_error_and_unknown_until_commit(kind):
    health = _healthy()
    health.record_write_outcome(DurableWriteOutcome(kind, "failed", True))
    assert await _published_codes(health) == ("continuity_metadata_unknown",)
    assert health.state == "error"
    assert health.runtime.causes == ("persistence_write_failing",)
    health.record_write_outcome(DurableWriteOutcome(kind, "committed", False))
    assert await _published_codes(health) == ()
    assert health.state == "ok"


@pytest.mark.spec("CA4-236/S7")
@pytest.mark.asyncio
async def test_failed_facts_write_is_continuity_unknown_only_with_loss_markers():
    health = _healthy()
    health.record_write_outcome(DurableWriteOutcome("facts", "failed", True))
    assert await _published_codes(health) == ()
    marker = object()
    assert await _published_codes(health, stream_losses=(marker,)) == (
        "continuity_metadata_unknown",
        "queue_overflow",
    )
    assert await _published_codes(health, pending_global_loss=marker) == (
        "continuity_metadata_unknown",
    )


@pytest.mark.parametrize(
    ("kind_retained", "facts_retained", "stream_loss", "global_pending", "expected"),
    [
        (False, False, False, False, False),
        (True, False, False, False, True),  # continuity kind alone
        (False, True, True, False, True),
        (False, False, True, False, False),  # facts flips
        (False, True, False, False, False),  # stream loss flips
        (False, True, False, True, True),  # global pending flips
    ],
)
@pytest.mark.asyncio
async def test_continuity_metadata_unknown_mcdc(
    kind_retained, facts_retained, stream_loss, global_pending, expected
):
    health = _healthy()
    if kind_retained:
        health.record_write_outcome(DurableWriteOutcome("continuity_watermark", "failed", True))
    if facts_retained:
        health.record_write_outcome(DurableWriteOutcome("facts", "failed", True))
    codes = await _published_codes(
        health,
        stream_losses=(object(),) if stream_loss else (),
        pending_global_loss=object() if global_pending else None,
    )
    assert ("continuity_metadata_unknown" in codes) is expected


@pytest.mark.parametrize(
    ("stream_loss", "global_loss", "closing", "expected"),
    [
        (False, False, False, False),
        (True, False, False, True),
        (False, True, False, True),
        (False, False, True, True),
    ],
)
@pytest.mark.asyncio
async def test_queue_overflow_mcdc(stream_loss, global_loss, closing, expected):
    codes = await _published_codes(
        _healthy(),
        stream_losses=(object(),) if stream_loss else (),
        global_loss=object() if global_loss else None,
        closing_global_loss=object() if closing else None,
    )
    assert ("queue_overflow" in codes) is expected


@pytest.mark.spec("CA4-236/S9")
@pytest.mark.asyncio
async def test_outbox_write_failure_is_recorded_without_degradation_code():
    health = _healthy()
    health.record_write_outcome(DurableWriteOutcome("notification_outbox", "failed", True))
    assert await _published_codes(health) == ()
    assert health.state == "error"
    record = health.persistence.records["notification_outbox"]
    assert record.failure_count == 1 and record.retained_failed_work


@pytest.mark.asyncio
async def test_active_cycle_waits_for_governance_writer_settlement(tmp_path, monkeypatch):
    path = tmp_path / "shared-writer.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="shared-writer-install",
        change_set_fingerprint="shared-writer-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    host = runtime.writer_host
    with connect(path) as connection:
        connection.execute(
            "INSERT INTO reaction_roots_v1 VALUES (?, ?, ?, ?)",
            ("routine", "generation-1", "admin-1", "2026-10-31T10:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO reaction_configurations_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "generation-1",
                "routine",
                0,
                "routine.actuation_bundle",
                "1",
                "fingerprint",
                "plan",
                "admin-1",
                "2026-10-31T10:00:00+00:00",
            ),
        )
    entered, release = asyncio.Event(), asyncio.Event()
    original_wait = host.wait

    async def held_wait(attempt):
        if attempt.kind == "reaction_governance":
            entered.set()
            await release.wait()
        return await original_wait(attempt)

    monkeypatch.setattr(host, "wait", held_wait)
    try:
        promotion = asyncio.create_task(
            runtime.command_reaction_authority(
                ReactionAuthorityRequest(
                    "promote",
                    "promotion-concurrent",
                    "correlation-1",
                    "admin-1",
                    "routine",
                    "generation-1",
                    None,
                ),
                is_admin=True,
            )
        )
        await asyncio.wait_for(entered.wait(), 5)
        cycle = asyncio.create_task(owner.run_once())
        await asyncio.sleep(0)
        release.set()
        assert (await promotion).outcome == "applied"
        await cycle
        await settle_writes(owner)
        with connect(path) as connection:
            assert (
                connection.execute("SELECT COUNT(*) FROM cycle_commit_markers_v1").fetchone()[0] > 0
            )
    finally:
        release.set()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_casa_occupancy_is_independent_of_room_physical_state(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    room_motion = states.get("binary_sensor.motion")
    casa_motion = states.get("binary_sensor.casa_motion")
    for motion in (room_motion, casa_motion):
        motion.state = "on"
        motion.last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(
            physical_room_and_casa_change_set(), area_names={}, states=states
        ),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="two-scope-occupancy-install",
        change_set_fingerprint="two-scope-occupancy-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        room_motion.state = "off"
        room_motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        semantic = [
            json.loads(data)["fact"]
            for (data,) in rows
            if json.loads(data)["fact"]["fact_type"] == "occupancy"
        ]
        by_scope = {
            scope: [fact["value"] for fact in semantic if fact["where"]["scope"] == scope]
            for scope in ("room", "casa")
        }
        assert by_scope == {
            "room": ["present", "absent"],
            "casa": ["present", "present"],
        }
        casa_motion.state = "off"
        casa_motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        semantic = [
            json.loads(data)["fact"]
            for (data,) in rows
            if json.loads(data)["fact"]["fact_type"] == "occupancy"
            and json.loads(data)["fact"]["where"]["scope"] == "casa"
        ]
        assert [fact["value"] for fact in semantic] == ["present", "present", "absent"]
        episodes = [
            json.loads(data)["fact"]
            for (data,) in rows
            if json.loads(data)["fact"]["fact_type"].startswith("occupancy.")
            and json.loads(data)["fact"]["fact_type"]
            in (
                "occupancy.departure",
                "occupancy.return",
            )
        ]
        assert [fact["fact_type"] for fact in episodes] == ["occupancy.departure"]
        assert episodes[0]["value"]["phase"] == "observed"
        assert episodes[0]["value"]["value"]["continuity"] == "contiguous"
        assert episodes[0]["value"]["value"]["from"] == "present"
        assert episodes[0]["value"]["value"]["to"] == "absent"
        casa_motion.state = "unavailable"
        casa_motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        casa_motion.state = "on"
        casa_motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        episodes = [
            json.loads(data)["fact"]
            for (data,) in rows
            if json.loads(data)["fact"]["fact_type"]
            in (
                "occupancy.departure",
                "occupancy.return",
            )
        ]
        assert [fact["fact_type"] for fact in episodes] == [
            "occupancy.departure",
            "occupancy.return",
        ]
        returned = episodes[-1]["value"]
        assert returned["value"]["continuity"] == "contiguous"
        assert len(returned["episode_key"]) == 64
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_room_occupancy_follows_physical_fusion_in_durable_cycles(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    motion = states.get("binary_sensor.motion")
    motion.state = "on"
    motion.last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(physical_room_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="room-occupancy-install",
        change_set_fingerprint="room-occupancy-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        motion.state = "off"
        motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT cycle_id, fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        facts = [(cycle, json.loads(data)["fact"]) for cycle, data in rows]
        physical = [
            (cycle, fact)
            for cycle, fact in facts
            if fact["fact_type"] == "occupancy.physical" and fact["where"]["scope"] == "room"
        ]
        semantic = [
            (cycle, fact)
            for cycle, fact in facts
            if fact["fact_type"] == "occupancy" and fact["where"]["scope"] == "room"
        ]
        assert [fact["value"] for _, fact in physical] == [True]
        assert [fact["value"] for _, fact in semantic] == ["present"]
        assert semantic[0][0] == physical[0][0]
        assert physical[0][1]["how"]["source"]["kind"] == "analyzer"
        assert physical[0][1]["how"]["source"]["source_id"] == "room_occupancy.living"
        assert semantic[0][1]["how"]["source"]["kind"] == "semantic_resolver"
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT cycle_id, fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        facts = [(cycle, json.loads(data)["fact"]) for cycle, data in rows]
        physical = [
            (cycle, fact)
            for cycle, fact in facts
            if fact["fact_type"] == "occupancy.physical" and fact["where"]["scope"] == "room"
        ]
        semantic = [
            (cycle, fact)
            for cycle, fact in facts
            if fact["fact_type"] == "occupancy" and fact["where"]["scope"] == "room"
        ]
        assert [fact["value"] for _, fact in physical] == [True, False]
        assert [fact["value"] for _, fact in semantic] == ["present", "absent"]
        assert semantic[1][0] == physical[1][0]
        motion.state = "unavailable"
        motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        semantic = [
            fact
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "occupancy"
            and fact["where"]["scope"] == "room"
        ]
        assert [fact["how"]["available"] for fact in semantic] == [True, True, False]
        assert semantic[-1]["value"] is None
    finally:
        await owner.aclose()
        await runtime.aclose()


def _kitchen_change_set():
    change_set = physical_room_change_set()
    motion = next(edit for edit in change_set["edits"] if edit["object_id"] == "motion")
    motion["payload"]["physical_evidence_vacancy"] = "sufficient"
    camera = json.loads(json.dumps(motion))
    camera["object_id"] = "camera"
    camera["payload"].update(
        sensor_id="camera",
        binding={
            "kind": "state_read_binding",
            "entity_id": "binary_sensor.camera",
            "source": "state",
        },
        fact_type="occupancy.evidence.camera.camera",
        physical_evidence_admission="corroborating",
        physical_evidence_vacancy="required",
        correlation_group="camera-living",
    )
    change_set["edits"].append(camera)
    change_set["edits"].sort(key=lambda item: (item["object_kind"], item["object_id"]))
    return change_set


def _room_facts(path, fact_type):
    with connect(path) as connection:
        rows = connection.execute(
            "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
        ).fetchall()
    return [
        fact
        for (data,) in rows
        if (fact := json.loads(data)["fact"])["fact_type"] == fact_type
        and fact["where"]["scope"] == "room"
    ]


@pytest.mark.spec("CA4-204/S2")
@pytest.mark.spec("CA4-204/S3")
@pytest.mark.spec("CA4-204/S5")
@pytest.mark.asyncio
async def test_kitchen_room_survives_camera_disagreement_and_loss_in_durable_cycles(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    items = {
        "binary_sensor.motion": states.get("binary_sensor.motion"),
        "binary_sensor.camera": SimpleNamespace(state="off", attributes={}),
    }
    base_get = states.get
    states = SimpleNamespace(get=lambda entity_id: items.get(entity_id) or base_get(entity_id))
    mmwave, camera = items["binary_sensor.motion"], items["binary_sensor.camera"]

    def observe(item, state):
        item.state = state
        item.last_reported = datetime.now(UTC)

    observe(mmwave, "on")
    observe(camera, "off")
    preview = stage_change_set_preview(
        stage_first_start_change_set(_kitchen_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="kitchen-install",
        change_set_fingerprint="kitchen-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())

    async def settle():
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)

    try:
        await run_cycle(owner)
        # S3: the mmWave blind spot reads False while the camera sees the person.
        observe(mmwave, "off")
        observe(camera, "on")
        await run_cycle(owner)
        await settle()
        continued = _room_facts(path, "occupancy.physical")[-1]
        assert continued["value"] is True
        assert continued["how"]["evidence"] == {"continued": True}
        assert continued["how"]["confidence"] == pytest.approx(0.5 / 1.5)
        semantic = _room_facts(path, "occupancy")
        assert [fact["value"] for fact in semantic] == ["present", "present"]
        assert semantic[-1]["how"]["evidence"] == {"route": "physical_continued"}
        # S5: the camera is lost; the sufficient mmWave False empties the room after the dwell.
        observe(camera, "unavailable")
        await run_cycle(owner)
        await settle()
        vacancy = _room_facts(path, "occupancy.physical")[-1]
        assert vacancy["value"] is False and vacancy["how"]["evidence"] == {}
        # S2: entry while the camera is still lost is an available absent -> present edge.
        observe(mmwave, "on")
        await run_cycle(owner)
        semantic = _room_facts(path, "occupancy")
        assert [fact["value"] for fact in semantic] == [
            "present",
            "present",
            "absent",
            "present",
        ]
        assert all(fact["how"]["available"] for fact in semantic)
        assert semantic[-1]["how"]["evidence"] == {"route": "physical"}
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_active_motion_is_written_once_per_change_with_staged_source(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="motion-install",
        change_set_fingerprint="motion-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(
        states=states,
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await run_cycle(owner)
        states.get("binary_sensor.motion").state = "on"
        states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            records = connection.execute(
                "SELECT kind, fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
            markers = connection.execute(
                "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
            ).fetchall()
            closure = connection.execute(
                "SELECT closed_cycle_id, open_slot FROM process_interruptions_v1"
            ).fetchone()
            intake = connection.execute(
                "SELECT binding_count, cycle_id FROM process_interruption_closures_v1"
            ).fetchone()
        assert [kind for kind, _ in records] == ["state"] * 11
        assert len(markers) == 3
        assert closure == (markers[0][0], None)
        assert intake == (2, markers[0][0])
        assert all(entry.outcome == "accounted" for entry in owner._accounting.ranges())
        motion = [
            record["fact"]
            for _, data in records
            if (record := json.loads(data))["fact"]["fact_type"]
            == "occupancy.evidence.motion.motion"
        ]
        assert [fact["value"] for fact in motion] == [False, True]
        assert all(fact["how"]["source"]["source_id"] == "motion" for fact in motion)
        assert all(
            fact["how"]["source"]["correlation_id"].startswith("ha-cycle-") for fact in motion
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_staged_fusion_runs_after_sensor_in_same_durable_cycle(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "motion_copy",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    decoded = replace(
        decoded,
        definitions=replace(decoded.definitions, fusions=(rule,)),
    )
    candidate = stage_change_set(
        decoded,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
    )
    preview = stage_change_set_preview(candidate, labels=reaction_descriptor_labels())
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="fusion-install",
        change_set_fingerprint="fusion-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    original_wait = runtime.writer_host.wait
    fact_outcomes = []

    async def capture_fact_commit(attempt):
        completion = await original_wait(attempt)
        if attempt.kind == "facts":
            fact_outcomes.append(completion.outcome)
        return completion

    monkeypatch.setattr(runtime.writer_host, "wait", capture_fact_commit)
    try:
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT cycle_id, ordinal, fact_bytes FROM cycle_facts_v1 "
                "ORDER BY cycle_id, ordinal"
            ).fetchall()
        facts = [(cycle, json.loads(data)["fact"]) for cycle, _, data in rows]
        assert facts[0][1]["fact_type"].startswith("actuator.channel_state.")
        assert [
            fact["fact_type"]
            for _, fact in facts[1:]
            if fact["fact_type"] in ("occupancy.evidence.motion.motion", "occupancy.direct.motion")
        ] == [
            "occupancy.evidence.motion.motion",
            "occupancy.direct.motion",
        ]
        assert len({cycle for cycle, _ in facts}) == 1
        copied = next(fact for _, fact in facts if fact["fact_type"] == "occupancy.direct.motion")
        assert copied["value"] is False
        assert copied["how"]["source"]["kind"] == "analyzer"
        assert copied["how"]["source"]["source_id"] == "motion_copy"
        states.get("binary_sensor.motion").state = "on"
        states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            changed = connection.execute(
                "SELECT cycle_id, fact_bytes FROM cycle_facts_v1 "
                "WHERE cycle_id > ? ORDER BY cycle_id, ordinal",
                (facts[0][0],),
            ).fetchall()
        changed_facts = [(cycle, json.loads(data)["fact"]) for cycle, data in changed]
        assert [
            fact["fact_type"]
            for _, fact in changed_facts
            if fact["fact_type"] in ("occupancy.evidence.motion.motion", "occupancy.direct.motion")
        ] == [
            "occupancy.evidence.motion.motion",
            "occupancy.direct.motion",
        ]
        assert changed_facts[0][0] == changed_facts[1][0]
        assert changed_facts[1][1]["value"] is True
        assert all(entry.outcome == "accounted" for entry in owner._accounting.ranges())
        assert fact_outcomes == ["committed", "committed"]
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_fusion_elapsed_deadline_recomputes_without_ha_read(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "motion_dwell",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.dwell.motion",
        where,
        Window(0.04),
    )
    decoded = replace(decoded, definitions=replace(decoded.definitions, fusions=(rule,)))
    candidate = stage_change_set(
        decoded,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
    )
    preview = stage_change_set_preview(candidate, labels=reaction_descriptor_labels())
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="dwell-install",
        change_set_fingerprint="dwell-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)

        def unexpected_read(_sensor, _when):
            raise AssertionError("Elapsed Fusion callback read HA")

        monkeypatch.setattr(owner._reader, "assess", unexpected_read)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT cycle_id, fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        facts = [(cycle, json.loads(data)["fact"]) for cycle, data in rows]
        derived = [
            (cycle, fact) for cycle, fact in facts if fact["fact_type"] == "occupancy.dwell.motion"
        ]
        assert len(derived) == 1
        assert derived[0][0] != facts[0][0]
        assert derived[0][1]["value"] is False
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_light_channel_edges_are_persisted_with_ca4_166_provenance(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="light-install",
        change_set_fingerprint="light-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await run_cycle(owner)
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        states.get("light.lamp").state = "unavailable"
        await run_cycle(owner)
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        channel = [
            fact
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"].startswith("actuator.channel_state.")
        ]
        assert len(channel) == 4
        assert [fact["how"]["available"] for fact in channel] == [
            True,
            True,
            False,
            True,
        ]
        assert [fact["value"]["origin"] for fact in (channel[0], channel[1], channel[3])] == [
            "initial",
            "unknown",
            "initial",
        ]
        assert channel[0]["value"]["changed_facets"] == []
        assert channel[1]["value"]["changed_facets"] == ["power"]
        assert channel[1]["value"]["observed_facets"] == {"power": "true"}
        assert all(
            fact["value"]["control_edge_id"] is None
            for fact in (channel[0], channel[1], channel[3])
        )
        assert all(
            fact["how"]["source"]["kind"] == "system"
            and fact["how"]["source"]["source_id"] == "layer0.channel_observation"
            and fact["how"]["source"]["source_type"] is None
            for fact in channel
        )
        assert len({fact["how"]["source"]["configuration_fingerprint"] for fact in channel}) == 1
        assert all(
            json.loads(data)["fact"]["fact_type"] != "actuator.manual_control" for (data,) in rows
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_observation_only_actuator_without_channel_does_not_need_manual_stream(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    edits = make_change_set()
    next(edit for edit in edits["edits"] if edit["object_kind"] == "actuator")["payload"][
        "channels"
    ] = []
    preview = stage_change_set_preview(
        stage_first_start_change_set(edits, area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="unbound-actuator-install",
        change_set_fingerprint="unbound-actuator-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        with connect(path) as connection:
            facts = [
                json.loads(data)["fact"]["fact_type"]
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            ]
        assert facts == [
            "occupancy.evidence.motion.motion",
            "presence.household",
            "occupancy.physical",
            "occupancy",
            "occupancy",
        ]
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_unreadable_channel_is_counted_and_does_not_hold_process_gap_open(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    states.get("light.lamp").state = "unavailable"
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="unavailable-install",
        change_set_fingerprint="unavailable-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        with connect(path) as connection:
            gap = connection.execute(
                "SELECT closed_cycle_id, open_slot FROM process_interruptions_v1"
            ).fetchone()
            bindings = connection.execute(
                "SELECT binding_count FROM process_interruption_closures_v1"
            ).fetchone()
            rows = connection.execute("SELECT fact_bytes FROM cycle_facts_v1").fetchall()
        assert gap == (1, None)
        assert bindings == (2,)
        channel = next(
            fact
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"].startswith("actuator.channel_state.")
        )
        assert channel["how"]["available"] is False
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_restart_opens_new_gap_and_closes_only_after_new_active_intake(tmp_path):
    path = tmp_path / "heima.sqlite3"
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    candidate = stage_first_start_change_set(make_change_set(), area_names={}, states=states)
    runtime = await start_ha_runtime(path)
    preview = stage_change_set_preview(candidate, labels=reaction_descriptor_labels())
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="restart-install",
        change_set_fingerprint="restart-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    first = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(first)
    finally:
        await first.aclose()
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        with connect(path) as connection:
            before = connection.execute(
                "SELECT open_slot FROM process_interruptions_v1 ORDER BY interruption_id"
            ).fetchall()
        assert before == [(None,), (1,)]
        assert restarted.stored_composition is not None
        restored = stage_change_set_preview(
            candidate,
            manifest=restarted.stored_composition.manifest,
            labels=reaction_descriptor_labels(),
        )
        restarted.install_restaged_composition(restored)
        second = HAActiveCycle(
            hass, restarted, restarted.active_composition, control=NoBusControlIngress()
        )
        try:
            await run_cycle(second)
        finally:
            await second.aclose()
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT closed_at, open_slot FROM process_interruptions_v1 ORDER BY interruption_id"
            ).fetchall()
            closures = connection.execute(
                "SELECT binding_count FROM process_interruption_closures_v1 "
                "ORDER BY interruption_id"
            ).fetchall()
        assert len(rows) == 2
        assert all(closed_at is not None and open_slot is None for closed_at, open_slot in rows)
        assert closures == [(2,), (2,)]
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_global_queue_overflow_is_durable_and_cannot_close_process_gap(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    wall = datetime.now(UTC)
    states.get("binary_sensor.motion").last_reported = wall
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="overflow-install",
        change_set_fingerprint="overflow-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    sample = [ClockSample(format_instant(wall), 0)]
    monkeypatch.setattr(owner._clock._source, "sample", lambda: sample[0])
    # The generated Room vacancy dwell is unrelated to queue overflow ordering.
    monkeypatch.setattr(owner._fusion, "_on_deadline", lambda _id, _deadline: None)
    owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
    try:
        await run_cycle(owner)
        with connect(path) as connection:
            loss = connection.execute(
                "SELECT first_lost_at, last_lost_at, open_slot FROM global_queue_loss_epochs_v1"
            ).fetchone()
            gap = connection.execute("SELECT open_slot FROM process_interruptions_v1").fetchone()
            marker_count = connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone()
        assert loss is not None and loss[0] <= loss[1] and loss[2] == 1
        assert gap == (1,)
        assert marker_count == (0,)
        assert all(entry.outcome == "accounted" for entry in owner._accounting.ranges())
        owner._queue.publish_capacity(32 * 1024 * 1024)
        sample[0] = ClockSample(format_instant(wall + timedelta(seconds=1)), 1_000_000_000)
        await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT open_slot FROM process_interruptions_v1"
            ).fetchone() == (None,)
            assert connection.execute(
                "SELECT open_slot FROM global_queue_loss_epochs_v1"
            ).fetchone() == (None,)
            assert connection.execute(
                "SELECT intake_cycle_id, binding_count, accounted_through "
                "FROM global_queue_loss_closures_v1"
            ).fetchone() == (2, 2, 15)
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        sample[0] = ClockSample(format_instant(wall + timedelta(seconds=2)), 2_000_000_000)
        await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM global_queue_loss_epochs_v1"
            ).fetchone() == (2,)
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_global_recovery_seeds_sensor_and_channel_over_successive_cycles(
    tmp_path,
    monkeypatch,
):
    original_batch = QueueAttemptBatchWrite.__call__

    def slow_batch(self, connection):
        time.sleep(0.02)
        return original_batch(self, connection)

    monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", slow_batch)
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="seed-install",
        change_set_fingerprint="seed-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM state_baseline_seeds_v1 "
                "WHERE fact_type LIKE 'occupancy.evidence.motion.%' "
                "OR fact_type LIKE 'actuator.channel_state.%'"
            ).fetchone() == (1,)
        await run_cycle(owner)
        with connect(path) as connection:
            seeds = connection.execute(
                "SELECT fact_type, seed_cycle_id FROM state_baseline_seeds_v1 "
                "WHERE fact_type LIKE 'occupancy.evidence.motion.%' "
                "OR fact_type LIKE 'actuator.channel_state.%' ORDER BY fact_type"
            ).fetchall()
            assert len(seeds) == 2
            assert seeds[0][0].startswith("actuator.channel_state.")
            assert seeds[1][0].startswith("occupancy.evidence.motion.")
            assert seeds[0][1] > seeds[1][1]
            assert connection.execute(
                "SELECT count(*) FROM state_baseline_seed_history_v1 "
                "WHERE fact_type LIKE 'occupancy.evidence.motion.%' "
                "OR fact_type LIKE 'actuator.channel_state.%'"
            ).fetchone() == (2,)
            assert connection.execute(
                "SELECT count(*) FROM state_baseline_seeds_v1 AS s "
                "JOIN cycle_facts_v1 AS f ON f.run_id = s.seed_run_id "
                "AND f.cycle_id = s.seed_cycle_id AND f.ordinal = s.seed_ordinal "
                "WHERE s.fact_type LIKE 'occupancy.evidence.motion.%' "
                "OR s.fact_type LIKE 'actuator.channel_state.%'"
            ).fetchone() == (2,)
        assert len(owner._seeded_keys) >= 2
        assert owner._queue.global_loss is None
    finally:
        await owner.aclose()
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        assert len(restarted.current_baseline_identity_keys) >= 2
        assert restarted.stored_composition is not None
        candidate = stage_first_start_change_set(make_change_set(), area_names={}, states=states)
        restored = stage_change_set_preview(
            candidate,
            manifest=restarted.stored_composition.manifest,
            labels=reaction_descriptor_labels(),
        )
        restarted.install_restaged_composition(restored)
        recovered = HAActiveCycle(
            hass, restarted, restarted.active_composition, control=NoBusControlIngress()
        )
        try:
            assert len(recovered._seeded_keys) >= 2
        finally:
            await recovered.aclose()
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_settled_seed_is_visible_before_queued_cycle_takes_write_lock(tmp_path, monkeypatch):
    path = tmp_path / "seed-settlement.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="seed-settlement-install",
        change_set_fingerprint="seed-settlement-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    entered, released = Event(), Event()
    original = QueueAttemptBatchWrite.__call__

    def held_batch(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    class SettlementLock(asyncio.Lock):
        armed = False

        def release(self):
            super().release()
            if self.armed and not owner._pending_writes:
                assert owner._seeded_keys

    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_batch)
        await owner.run_once()
        assert await asyncio.to_thread(entered.wait, 5)
        lock = SettlementLock()
        owner._write_lock = lock
        await lock.acquire()
        released.set()
        await asyncio.sleep(0.01)
        queued_cycle = asyncio.create_task(owner.run_once())
        lock.armed = True
        lock.release()
        await queued_cycle
        await settle_writes(owner)
        assert owner._seeded_keys
    finally:
        released.set()
        if owner._write_lock.locked():
            owner._write_lock.release()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_pending_baseline_seed_is_not_duplicated_by_later_state_change(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="pending-seed-install",
        change_set_fingerprint="pending-seed-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    original = QueueAttemptBatchWrite.__call__
    written_cycles = []

    def fail_cycle_two(self, connection):
        raise RuntimeError("before COMMIT")

    def record_write(self, connection):
        written_cycles.append(tuple(batch.marker.cycle_id for batch in self.cycle_batches))
        return original(self, connection)

    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_cycle_two)
        await run_cycle(owner)
        assert len(owner._pending_writes) == 1
        cycle_two = owner._pending_writes[0][0]
        (key,) = cycle_two.pending_seed_keys
        if key.fact_type == "occupancy.evidence.motion.motion":
            source = states.get("binary_sensor.motion")
            source.state = "on"
            source.last_reported = datetime.now(UTC)
        else:
            assert key.fact_type.startswith("actuator.channel_state.")
            source = states.get("light.lamp")
            source.state = "on"
            source.last_changed = datetime.now(UTC)
        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", record_write)
        await run_cycle(owner)
        assert not owner._blocked
        assert not cycle_two._blocked
        assert not owner._pending_writes
        assert written_cycles == [(2, 3)]
        with connect(path) as connection:
            assert connection.execute(
                "SELECT seed_cycle_id FROM state_baseline_seeds_v1 WHERE fact_type = ?",
                (key.fact_type,),
            ).fetchall() == [(2,)]
            facts = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 WHERE cycle_id = 3"
            ).fetchall()
        assert any(json.loads(data)["fact"]["fact_type"] == key.fact_type for (data,) in facts)
        await run_cycle(owner)
        assert not owner._blocked
        assert not owner._pending_writes
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_global_recovery_reasserts_stable_fusion_after_its_inputs(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    decoded = decode_first_start_with_rooms(make_change_set())
    where = Location("room", room_id="living")
    rule = FusionRule(
        "motion_copy",
        (FactRef("occupancy.evidence.motion.motion", where),),
        DirectStrategy(),
        "occupancy.direct.motion",
        where,
    )
    candidate = stage_change_set(
        replace(decoded, definitions=replace(decoded.definitions, fusions=(rule,))),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"}),
    )
    preview = stage_change_set_preview(candidate, labels=reaction_descriptor_labels())
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="fusion-seed-install",
        change_set_fingerprint="fusion-seed-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        for _ in range(5):
            await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_type, where_key FROM state_baseline_seeds_v1"
            ).fetchall()
        durable_keys = {
            state_identity_key(fact_type, location_from_key_json(where_key))
            for fact_type, where_key in rows
        }
        assert durable_keys == owner._seeded_keys
        claims = runtime.active_composition.producers.composition.state_claims
        required_types = {
            next(
                claim.fact_type
                for claim in claims
                if claim.fact_type.startswith("actuator.channel_state.")
            ),
            "occupancy.direct.motion",
            "occupancy.evidence.motion.motion",
            "presence.household",
        }
        required_keys = {
            state_identity_key(claim.fact_type, claim.where)
            for claim in claims
            if claim.fact_type in required_types
        }
        assert {key.fact_type for key in required_keys} == required_types
        assert required_keys <= durable_keys
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_recovery_baseline_waits_for_space_without_new_queue_loss(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="seed-budget-install",
        change_set_fingerprint="seed-budget-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 512)
        await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM state_baseline_seeds_v1"
            ).fetchone() == (0,)
            assert connection.execute(
                "SELECT count(*) FROM global_queue_loss_epochs_v1"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT open_slot FROM global_queue_loss_epochs_v1"
            ).fetchone() == (None,)
        current = owner._coordinator.current(owner._baseline_keys[0])
        assert current is not None
        order = AppendOrder(100, 1)
        exact_capacity = (
            owner._queue.accounted_bytes
            + len(queued_fact_bytes(current.fact, order))
            + len(CycleCommitMarker(order.cycle_id, current.fact.when).projection().canonical_bytes)
        )
        owner._queue.publish_capacity(exact_capacity)
        batch = object.__new__(ActiveCycleQueueOwner)
        batch._queue = owner._queue
        assert batch.can_admit_baseline(current.fact, order)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM state_baseline_seeds_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_open_global_overflow_closes_after_fresh_restart_intake(tmp_path):
    path = tmp_path / "heima.sqlite3"
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    candidate = stage_first_start_change_set(make_change_set(), area_names={}, states=states)
    runtime = await start_ha_runtime(path)
    preview = stage_change_set_preview(candidate, labels=reaction_descriptor_labels())
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="overflow-restart-install",
        change_set_fingerprint="overflow-restart-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    first = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    first._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
    try:
        await run_cycle(first)
    finally:
        await first.aclose()
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        assert restarted.open_global_epoch is not None
        original_epoch = restarted.open_global_epoch[0]
        assert restarted.stored_composition is not None
        restored = stage_change_set_preview(
            candidate,
            manifest=restarted.stored_composition.manifest,
            labels=reaction_descriptor_labels(),
        )
        restarted.install_restaged_composition(restored)
        second = HAActiveCycle(
            hass, restarted, restarted.active_composition, control=NoBusControlIngress()
        )
        try:
            assert second._queue.global_loss is restarted.open_global_epoch[1]
            await run_cycle(second)
            second._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
            await run_cycle(second)
        finally:
            await second.aclose()
        with connect(path) as connection:
            epochs = connection.execute(
                "SELECT epoch_id, open_slot FROM global_queue_loss_epochs_v1 "
                "ORDER BY invalidation_cycle_id"
            ).fetchall()
            assert epochs[0] == (original_epoch, None)
            assert len(epochs) == 2 and epochs[1][0] != original_epoch
            assert epochs[1][1] == 1
            assert connection.execute(
                "SELECT epoch_id FROM global_queue_loss_closures_v1"
            ).fetchone() == (original_epoch,)
            assert connection.execute(
                "SELECT open_slot FROM process_interruptions_v1 ORDER BY interruption_id"
            ).fetchall() == [(None,)]
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_two_global_overflows_in_one_run_use_successive_durable_epochs(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="two-epochs-install",
        change_set_fingerprint="two-epochs-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        await run_cycle(owner)
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        with connect(path) as connection:
            epochs = connection.execute(
                "SELECT epoch_id, open_slot FROM global_queue_loss_epochs_v1 "
                "ORDER BY invalidation_cycle_id"
            ).fetchall()
            closures = connection.execute(
                "SELECT epoch_id FROM global_queue_loss_closures_v1"
            ).fetchall()
        assert epochs == [
            (owner._run_id + "-overflow-1", None),
            (owner._run_id + "-overflow-2", 1),
        ]
        assert closures == [(epochs[0][0],)]
        original_close = owner._try_global_close
        injected = False
        attempted_after_failure = False

        async def close_after_unrelated_failure():
            nonlocal injected, attempted_after_failure
            if attempted_after_failure:
                return False
            if owner._global_closure is not None and not injected:
                injected = True

                def unrelated_failure(_connection):
                    raise RuntimeError("unrelated writer failure")

                async with runtime.writer_host.exclusive():
                    unrelated = runtime.writer_host.dispatch(
                        "facts", unrelated_failure, write_pending=True
                    )
                    failed = await runtime.writer_host.wait(unrelated)
                    assert isinstance(failed.error, RuntimeError)
                    runtime.writer_host.settle(unrelated, failed, retained=False)
                attempted_after_failure = True
            return await original_close()

        monkeypatch.setattr(owner, "_try_global_close", close_after_unrelated_failure)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        await run_cycle(owner)
        assert injected
        assert owner._global_closure is not None
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM global_queue_loss_closures_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_failed_active_batch_retries_all_cycles_in_one_write(tmp_path, monkeypatch, caplog):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="retry-install",
        change_set_fingerprint="retry-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    assert owner.retry_queue_budget.capacity_bytes == owner.retry_queue.capacity_bytes == 33554432
    assert owner.retry_queue_budget.source == "floor"
    committed_cycles = []
    owner._notification_pairs = SimpleNamespace(
        admit_pending=lambda *_args, **_kwargs: None,
        on_batch_committed=committed_cycles.append,
    )
    original = QueueAttemptBatchWrite.__call__
    original_close = owner._close_interruption
    close_calls = 0

    async def counted_close(intake):
        nonlocal close_calls
        close_calls += 1
        await original_close(intake)

    owner._close_interruption = counted_close
    calls = 0

    def fail_twice(self, connection):
        nonlocal calls
        calls += 1
        if calls <= 2:
            raise RuntimeError("before COMMIT")
        return original(self, connection)

    monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_twice)
    try:
        await run_cycle(owner)
        assert owner._queue.pending_orders
        assert not owner._read_producer_accounting(
            format_instant(datetime.now(UTC))
        ).inventory_complete
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (0,)
        await run_cycle(owner)
        assert max(order.cycle_id for order in owner._queue.pending_orders) == 2
        assert len(owner._pending_writes) == 2
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (0,)
        await run_cycle(owner)
        assert not owner._pending_writes
        assert not owner._queue.pending_orders
        assert calls == 3
        assert committed_cycles == [1, 2, 3]
        assert close_calls == 1
        assert "already dispatched" not in caplog.text
        assert owner._accounting._first_loss_declared_sequence is None
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (3,)
            assert connection.execute(
                "SELECT open_slot FROM process_interruptions_v1"
            ).fetchone() == (None,)

        def unrelated_failure(_connection):
            raise RuntimeError("unrelated writer failure")

        async with runtime.writer_host.exclusive():
            unrelated = runtime.writer_host.dispatch("facts", unrelated_failure, write_pending=True)
            failed = await runtime.writer_host.wait(unrelated)
            assert isinstance(failed.error, RuntimeError)
            runtime.writer_host.settle(unrelated, failed, retained=False)
        await run_cycle(owner)
        assert len(owner._pending_writes) == 1
        assert calls == 3
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (3,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_later_cycle_overflow_resolves_earlier_pending_obligation(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="cross-cycle-overflow-install",
        change_set_fingerprint="cross-cycle-overflow-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    original = QueueAttemptBatchWrite.__call__
    failed = False

    def fail_once(self, connection):
        nonlocal failed
        if not failed:
            failed = True
            raise RuntimeError("before COMMIT")
        return original(self, connection)

    monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_once)
    try:
        await run_cycle(owner)
        first_batch = owner._pending_writes[0][0]
        assert first_batch.cycle_id == 1
        resolutions = []
        original_dispatch = owner._accounting.dispatch

        def capture_dispatch(*args, **kwargs):
            resolutions.extend(args[2])
            return original_dispatch(*args, **kwargs)

        monkeypatch.setattr(owner._accounting, "dispatch", capture_dispatch)
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        assert not owner._pending_writes
        assert all(entry.outcome == "accounted" for entry in owner._accounting.ranges())
        assert owner._accounting._first_loss_declared_sequence is not None
        assert ("global", "") not in first_batch._loss_items
        assert (
            next(
                resolution.outcome
                for resolution in resolutions
                if resolution.item is first_batch._marker_item
            )
            == "loss_declared"
        )
        with connect(path) as connection:
            assert (
                connection.execute("SELECT count(*) FROM global_queue_loss_epochs_v1").fetchone()[0]
                >= 1
            )
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1 WHERE cycle_id = 1"
            ).fetchone() == (0,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.generated_room_exit
async def test_next_cycle_runs_while_failed_global_closure_is_pending(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="closure-retry-install",
        change_set_fingerprint="closure-retry-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    original = GlobalEpochClosureWrite.__call__
    calls = 0
    allow_success = False

    def fail_until_released(self, connection):
        nonlocal calls
        calls += 1
        if not allow_success:
            raise RuntimeError("before closure COMMIT")
        return original(self, connection)

    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        monkeypatch.setattr(GlobalEpochClosureWrite, "__call__", fail_until_released)
        await run_cycle(owner)
        assert owner._global_closure is not None
        with connect(path) as connection:
            marker_count = connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone()
        await run_cycle(owner)
        assert owner._global_closure is not None
        assert len(owner._pending_writes) == 1
        assert owner._pending_writes[0][0].cycle_id == 3
        with connect(path) as connection:
            assert (
                connection.execute("SELECT count(*) FROM cycle_commit_markers_v1").fetchone()
                == marker_count
            )
        allow_success = True
        await run_cycle(owner)
        assert not owner._pending_writes
        with connect(path) as connection:
            assert connection.execute(
                "SELECT open_slot FROM global_queue_loss_epochs_v1"
            ).fetchone() == (None,)
            assert (
                connection.execute("SELECT count(*) FROM cycle_commit_markers_v1").fetchone()[0]
                > marker_count[0]
            )
        assert calls >= 3
        assert owner._global_closure is None
        with connect(path) as connection:
            assert connection.execute(
                "SELECT open_slot FROM global_queue_loss_epochs_v1"
            ).fetchone() == (None,)
            assert connection.execute(
                "SELECT count(*) FROM global_queue_loss_closures_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_interrupted_global_close_settles_and_blocks_reentry(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="close-cancel-install",
        change_set_fingerprint="close-cancel-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner._queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES)
        await run_cycle(owner)
        owner._queue.publish_capacity(32 * 1024 * 1024)
        original_wait = runtime.writer_host.wait
        calls = 0
        interrupted = False

        async def interrupted_wait(attempt):
            nonlocal calls, interrupted
            completion = await original_wait(attempt)
            if attempt.kind == "global_closure":
                calls += 1
            if attempt.kind == "global_closure" and not interrupted:
                interrupted = True
                raise asyncio.CancelledError
            return completion

        monkeypatch.setattr(runtime.writer_host, "wait", interrupted_wait)
        with pytest.raises(asyncio.CancelledError):
            await run_cycle(owner)
        assert calls == 2
        assert runtime.writer_host.active is None
        with pytest.raises(RuntimeError, match="closed or blocked"):
            await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM global_queue_loss_closures_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_active_sensor_diagnostic_reaches_ha_log(tmp_path, monkeypatch, caplog):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="diagnostic-install",
        change_set_fingerprint="diagnostic-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    monkeypatch.setattr(
        owner._reader,
        "assess",
        lambda _sensor, _when: AssessedSensorReading(False, None, None, ("device_class_drift",)),
    )
    try:
        await run_cycle(owner)
        assert any("device_class_drift" in record.getMessage() for record in caplog.records)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_failed_ha_read_aborts_cycle_and_blocks_reentry(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="read-fault-install",
        change_set_fingerprint="read-fault-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())

    def failed_read(_sensor, _when):
        raise ValueError("HA read failed")

    monkeypatch.setattr(owner._reader, "assess", failed_read)
    try:
        with pytest.raises(ValueError, match="HA read failed"):
            await run_cycle(owner)
        with pytest.raises(RuntimeError, match="closed or blocked"):
            await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_ha_listener_tracks_only_staged_sensor_and_unsubscribes(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="listener-install",
        change_set_fingerprint="listener-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    captured = {}

    def track(_hass, entity_ids, callback):
        captured["entities"] = entity_ids
        captured["callback"] = callback
        return lambda: captured.setdefault("unsubscribed", True)

    monkeypatch.setattr(
        active_cycle,
        "import_module",
        lambda name: (
            SimpleNamespace(async_track_state_change_event=track)
            if name == "homeassistant.helpers.event"
            else SimpleNamespace(callback=lambda handler: handler)
        ),
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        owner.start()
        assert captured["entities"] == ("binary_sensor.motion", "light.lamp")
        await drain(owner)
        states.get("binary_sensor.motion").state = "on"
        states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
        captured["callback"](object())
        await drain(owner)
        with connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (11,)
    finally:
        await owner.aclose()
        await runtime.aclose()
    assert captured["unsubscribed"]


@pytest.mark.asyncio
async def test_closed_cycle_cannot_write_again(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="closed-install",
        change_set_fingerprint="closed-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await owner.aclose()
        with pytest.raises(RuntimeError, match="closed or blocked"):
            await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_clock_gap_boundaries_are_durable_before_changed_cycle_batch(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="clock-install",
        change_set_fingerprint="clock-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    first = datetime.now(UTC)
    shifted = first + timedelta(seconds=10)
    samples = iter(
        (
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(shifted), 1_000_000_000),
            ClockSample(format_instant(shifted), 1_000_000_000),
        )
    )
    monkeypatch.setattr(owner._clock._source, "sample", lambda: next(samples))
    try:
        await run_cycle(owner)
        await run_cycle(owner)
        with connect(path) as connection:
            boundaries = connection.execute(
                "SELECT boundary, when_utc FROM clock_gap_boundaries_v1 ORDER BY boundary DESC"
            ).fetchall()
            markers = connection.execute("SELECT count(*) FROM cycle_commit_markers_v1").fetchone()
        assert boundaries == [
            ("opening", format_instant(first)),
            ("closing", format_instant(shifted)),
        ]
        assert markers == (2,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_failed_clock_boundary_retries_before_original_batch(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="clock-retry-install",
        change_set_fingerprint="clock-retry-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    first = datetime.now(UTC)
    # The generated Room vacancy dwell must not start a parallel drain during this retry test.
    monkeypatch.setattr(owner._fusion, "_on_deadline", lambda _id, _deadline: None)
    shifted = first + timedelta(seconds=10)
    samples = iter(
        (
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(shifted), 1_000_000_000),
            ClockSample(format_instant(shifted), 1_000_000_000),
        )
    )
    monkeypatch.setattr(
        owner._clock._source,
        "sample",
        lambda: next(samples, ClockSample(format_instant(shifted), 1_000_000_000)),
    )
    original = ClockGapBoundaryWrite.__call__
    calls = 0
    failed_calls = {1, 2}

    def fail_selected_boundaries(self, connection):
        nonlocal calls
        calls += 1
        if calls in failed_calls:
            raise RuntimeError("clock boundary write failed")
        return original(self, connection)

    try:
        await run_cycle(owner)
        monkeypatch.setattr(ClockGapBoundaryWrite, "__call__", fail_selected_boundaries)
        await run_cycle(owner)
        assert len(owner._pending_writes) == 1
        assert owner._gap_retry_failed
        await run_cycle(owner)
        assert len(owner._pending_writes) == 2
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
        assert await owner._flush_pending_write()
        assert owner._gap_retry_failed is False
        with connect(path) as connection:
            assert connection.execute(
                "SELECT boundary FROM clock_gap_boundaries_v1 ORDER BY boundary DESC"
            ).fetchall() == [("opening",), ("closing",)]
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (3,)

        def unrelated_failure(_connection):
            raise RuntimeError("unrelated writer failure")

        async with runtime.writer_host.exclusive():
            unrelated = runtime.writer_host.dispatch("facts", unrelated_failure, write_pending=True)
            failed = await runtime.writer_host.wait(unrelated)
            assert isinstance(failed.error, RuntimeError)
            runtime.writer_host.settle(unrelated, failed, retained=False)
        later = shifted + timedelta(seconds=20)
        monkeypatch.setattr(
            owner._clock._source,
            "sample",
            lambda: ClockSample(format_instant(later), 2_000_000_000),
        )
        failed_calls.add(calls + 1)
        await run_cycle(owner)
        assert len(owner._pending_writes) == 1
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM clock_gap_boundaries_v1"
            ).fetchone() == (2,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_active_periodic_clock_advances_accounted_watermark(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="periodic-install",
        change_set_fingerprint="periodic-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    wall = datetime.now(UTC)
    sample = [ClockSample(format_instant(wall), 0)]
    monkeypatch.setattr(owner._clock._source, "sample", lambda: sample[0])
    try:
        await run_cycle(owner)
        assert owner._clock_recurrence.start() is None
        sample[0] = ClockSample(format_instant(wall + timedelta(seconds=60)), 60_000_000_000)
        owner._clock_recurrence._on_due(None)
        await owner._clock_recurrence.wait_idle()
        with connect(path) as connection:
            assert connection.execute(
                "SELECT observed_at FROM continuity_watermark_v1"
            ).fetchone() == (sample[0].wall,)
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cycle_completes_while_clock_watermark_worker_is_blocked(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "watermark-blocked.sqlite3")
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="watermark-blocked-install",
        change_set_fingerprint="watermark-blocked-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    entered, released = Event(), Event()
    original = ContinuityWatermarkWrite.__call__

    def held_watermark(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    wall = datetime.now(UTC)
    sample = [ClockSample(format_instant(wall), 0)]
    monkeypatch.setattr(owner._clock._source, "sample", lambda: sample[0])
    try:
        await run_cycle(owner)
        assert owner._clock_recurrence.start() is None
        monkeypatch.setattr(ContinuityWatermarkWrite, "__call__", held_watermark)
        sample[0] = ClockSample(format_instant(wall + timedelta(seconds=60)), 60_000_000_000)
        owner._clock_recurrence._on_due(None)
        assert await asyncio.to_thread(entered.wait, 5)
        await asyncio.wait_for(owner.run_once(), 5)
        released.set()
        await owner._clock_recurrence.wait_idle()
        await settle_writes(owner)
        assert not owner._blocked
    finally:
        released.set()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_aclose_flushes_last_sealed_batch(tmp_path):
    path = tmp_path / "aclose-flush.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="aclose-flush-install",
        change_set_fingerprint="aclose-flush-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await owner.run_once()
        await owner.aclose()
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-234/S1")
async def test_closed_active_cycle_does_not_arm_retention_job(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "closed-retention.sqlite3")
    states = sample_states()
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="closed-retention-install",
        change_set_fingerprint="closed-retention-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await owner.aclose()
        owner._retention_maintenance.on_batch(
            QueueBatchRetentionResult(
                True, (("signal", owner._clock.read_execution().cycle_instant),), (), False
            )
        )
        assert not any(
            job.owner == "retention_maintenance" for job in owner._scheduler.pending_jobs
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-234/S9")
@pytest.mark.spec("CA4-235/S7")
@pytest.mark.parametrize("metadata", (False, True))
async def test_failed_maintenance_step_stays_due_until_next_writer_request(
    tmp_path, monkeypatch, metadata
):
    path = tmp_path / "maintenance-retry.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="maintenance-retry-install",
        change_set_fingerprint="maintenance-retry-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    outcomes = []
    unsubscribe = runtime.writer_host.listen_outcome(outcomes.append)
    step_type = ProcessMetadataStep if metadata else CountRetentionStep
    original = step_type.__call__
    with connect(path) as connection:
        record_bytes_before = connection.execute(
            "SELECT record_bytes FROM fact_store_retention_v1"
        ).fetchone()[0]

    def fail(_step, connection):
        if metadata:
            connection.execute("UPDATE fact_store_retention_v1 SET record_bytes = record_bytes + 1")
        raise RuntimeError("maintenance disk failure")

    try:
        if metadata:
            owner._retention_maintenance._process_metadata_due = True
        else:
            owner._retention_maintenance.on_batch(
                QueueBatchRetentionResult(True, (), ("signal",), False)
            )
        monkeypatch.setattr(step_type, "__call__", fail)
        owner._request_writer()
        await owner._wait_writer_idle()
        assert owner._retention_maintenance.due
        assert owner._maintenance_suspended
        assert not owner._blocked
        if metadata:
            with connect(path) as connection:
                assert connection.execute(
                    "SELECT record_bytes FROM fact_store_retention_v1"
                ).fetchone() == (record_bytes_before,)
        assert [(outcome.kind, outcome.retained) for outcome in outcomes] == [
            ("retention_maintenance", True)
        ]
        monkeypatch.setattr(step_type, "__call__", original)
        owner._request_writer()
        await owner._wait_writer_idle()
        assert not owner._retention_maintenance.due
        assert not owner._maintenance_retry_failed
        assert len(outcomes) == 1
        owner._retention_maintenance.on_batch(
            QueueBatchRetentionResult(True, (), ("signal",), False)
        )
        original_wait = runtime.writer_host.wait
        calls = 0

        async def interrupted_wait(attempt):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise asyncio.CancelledError
            return await original_wait(attempt)

        monkeypatch.setattr(runtime.writer_host, "wait", interrupted_wait)
        with pytest.raises(asyncio.CancelledError):
            await owner._run_maintenance_turn()
        assert calls == 2
        assert runtime.writer_host.active is None
        assert owner._retention_maintenance.next_turn().phase == "arm"
        assert owner._retry_timer is not None
    finally:
        unsubscribe()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-234/S3")
@pytest.mark.spec("CA4-234/S11")
async def test_cycle_does_not_wait_for_slow_maintenance_and_backlog_drains(tmp_path, monkeypatch):
    path = tmp_path / "maintenance-slow.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="maintenance-slow-install",
        change_set_fingerprint="maintenance-slow-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    entered, released = Event(), Event()
    original = MeasureRetentionFootprint.__call__
    outcomes = []
    unsubscribe = None

    def held_measure(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    try:
        await run_cycle(owner)
        unsubscribe = runtime.writer_host.listen_outcome(outcomes.append)
        with connect(path) as connection:
            committed_before = connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone()[0]
        monkeypatch.setattr(MeasureRetentionFootprint, "__call__", held_measure)
        owner._retention_maintenance.on_batch(QueueBatchRetentionResult(True, (), (), False))
        owner._retention_maintenance.on_batch(QueueBatchRetentionResult(True, (), (), True))
        owner._request_writer()
        assert await asyncio.to_thread(entered.wait, 5)
        await asyncio.wait_for(owner.run_once(), 5)
        await asyncio.wait_for(owner.run_once(), 5)
        assert len(owner._pending_writes) >= 2
        released.set()
        await owner._wait_writer_idle()
        assert not owner._pending_writes
        assert [outcome.kind for outcome in outcomes[:2]] == [
            "retention_maintenance",
            "facts",
        ]
        with connect(path) as connection:
            assert (
                connection.execute("SELECT count(*) FROM cycle_commit_markers_v1").fetchone()[0]
                >= committed_before + 2
            )
    finally:
        released.set()
        if unsubscribe is not None:
            unsubscribe()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_periodic_watermark_inventory_uses_owner_generation(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="periodic-health-install",
        change_set_fingerprint="periodic-health-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    observed_at = format_instant(datetime.now(UTC))
    try:
        assert not owner._read_producer_accounting(observed_at).inventory_complete
        await run_cycle(owner)
        assert owner._read_producer_accounting(observed_at).inventory_complete
        hass.is_running = False
        assert not owner._read_producer_accounting(observed_at).inventory_complete
        hass.is_running = True
        owner._blocked = True
        assert not owner._read_producer_accounting(observed_at).inventory_complete
        owner._blocked = False
        runtime._active_composition = None
        assert owner._read_producer_accounting(observed_at).inventory_complete
        runtime._active_composition = preview
        owner._closed = True
        assert not owner._read_producer_accounting(observed_at).inventory_complete
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_interrupted_writer_wait_settles_durable_batch_and_blocks_reentry(
    tmp_path, monkeypatch
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="cancel-install",
        change_set_fingerprint="cancel-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    original_wait = runtime.writer_host.wait
    calls = 0

    async def interrupted_wait(attempt):
        nonlocal calls
        calls += 1
        completion = await original_wait(attempt)
        if calls == 1:
            raise asyncio.CancelledError
        return completion

    monkeypatch.setattr(runtime.writer_host, "wait", interrupted_wait)
    try:
        with pytest.raises(asyncio.CancelledError):
            await run_cycle(owner)
        assert calls == 3
        assert owner._interruption_closed
        assert runtime.writer_host.active is None
        with connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (6,)
        with pytest.raises(RuntimeError, match="closed or blocked"):
            await run_cycle(owner)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_interrupted_clock_boundary_settles_before_blocking(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="clock-cancel-install",
        change_set_fingerprint="clock-cancel-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    first = datetime.now(UTC)
    shifted = first + timedelta(seconds=10)
    samples = iter(
        (
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(first), 0),
            ClockSample(format_instant(shifted), 1_000_000_000),
            ClockSample(format_instant(shifted), 1_000_000_000),
        )
    )
    monkeypatch.setattr(owner._clock._source, "sample", lambda: next(samples))
    try:
        await run_cycle(owner)
        original_wait = runtime.writer_host.wait
        waits = 0

        async def interrupted_wait(attempt):
            nonlocal waits
            completion = await original_wait(attempt)
            if attempt.kind == "clock_boundary":
                waits += 1
                if waits == 1:
                    raise asyncio.CancelledError
            return completion

        monkeypatch.setattr(runtime.writer_host, "wait", interrupted_wait)
        with pytest.raises(asyncio.CancelledError):
            await run_cycle(owner)
        assert waits == 2
        assert runtime.writer_host.active is None
        with pytest.raises(RuntimeError, match="closed or blocked"):
            await run_cycle(owner)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT boundary FROM clock_gap_boundaries_v1"
            ).fetchall() == [("opening",)]
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (1,)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_replacement_owner_inherits_closed_process_interruption(tmp_path):
    """A configuration swap replaces the owner, not the process: its gap stays closed."""
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="motion-install",
        change_set_fingerprint="motion-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    health = HealthProjection()
    hass = SimpleNamespace(
        states=states,
        loop=asyncio.get_running_loop(),
        is_running=True,
        data={"heima_health": health},
    )
    first = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(first)
        await run_cycle(first)
        assert first._interruption_closed
    finally:
        await first.aclose()
    replacement = HAActiveCycle(
        hass, runtime, runtime.active_composition, control=NoBusControlIngress()
    )
    try:
        assert replacement._interruption_closed
        await run_cycle(replacement)
        await asyncio.sleep(0)
        assert "process_interruption" not in health._degradations
        with connect(path) as connection:
            closures = connection.execute(
                "SELECT COUNT(*) FROM process_interruption_closures_v1"
            ).fetchone()[0]
        assert closures == 1
    finally:
        await replacement.aclose()
        await runtime.aclose()
