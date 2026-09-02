"""Tests for runtime recovery classification."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from homeassistant.util import dt as dt_util

from custom_components.heima.runtime.checkpoint_store import (
    CheckpointEntityState,
    RuntimeCheckpoint,
)
from custom_components.heima.runtime.contracts import (
    ApplyPlan,
    ApplyStep,
    admin_command_step_source,
)
from custom_components.heima.runtime.domains.people import PeopleResult
from custom_components.heima.runtime.engine import HeimaEngine
from custom_components.heima.runtime.manual_hold import ManualHoldReason, ManualHoldScope
from custom_components.heima.runtime.plugin_contracts import InvariantViolation
from custom_components.heima.runtime.reactions.base import HeimaReaction
from custom_components.heima.runtime.reactions.context_conditioned_lighting import (
    ContextConditionedLightingReaction,
)
from custom_components.heima.runtime.recovery import (
    CheckpointRecoveryStatus,
    CriticalEntityState,
    RecoveryConfig,
    RecoveryContext,
    RecoveryEvaluationInput,
    RecoveryManager,
)
from custom_components.heima.runtime.snapshot import DecisionSnapshot
from custom_components.heima.runtime.state_store import CanonicalState


def _entity(entity_id: str, state: str, device_class: str = "") -> CriticalEntityState:
    return CriticalEntityState(
        entity_id=entity_id,
        domain=entity_id.split(".", 1)[0],
        state=state,
        device_class=device_class,
    )


class _FakeStates:
    def __init__(self, states=None):
        self._states = states or {}

    def get(self, _entity_id: str):
        return self._states.get(_entity_id)

    def set(self, entity_id: str, state: str) -> None:
        self._states[entity_id] = SimpleNamespace(state=state, attributes={})


class _FakeBus:
    def async_fire(self, _event_type: str, _data: dict) -> None:
        return None


class _FakeServices:
    def async_services(self) -> dict[str, dict]:
        return {}


class _FakeSnapshotStore:
    def __init__(self) -> None:
        self.appended = 0

    async def async_append_if_changed(self, _snapshot) -> bool:
        self.appended += 1
        return True


class _AlwaysViolatesCheck:
    check_id = "unit_violation"
    default_debounce_s = 0.0
    default_re_emit_interval_s = 0.0

    def check(self, _snapshot, _domain_results):
        return InvariantViolation(
            check_id=self.check_id,
            severity="critical",
            anomaly_type="unit_violation",
            description="Unit violation",
        )


class _FakeReaction(HeimaReaction):
    @property
    def reaction_id(self) -> str:
        return "fake_reaction"


class _FakeReactionWithId(HeimaReaction):
    def __init__(self, reaction_id: str) -> None:
        self._reaction_id = reaction_id

    @property
    def reaction_id(self) -> str:
        return self._reaction_id


class _FakeRoomReaction(_FakeReactionWithId):
    def __init__(self, reaction_id: str, room_id: str) -> None:
        super().__init__(reaction_id)
        self._room_id = room_id

    def diagnostics(self) -> dict:
        return {"room_id": self._room_id}


def test_recovery_manager_starts_normal_with_no_critical_entities() -> None:
    manager = RecoveryManager()

    context = manager.evaluate(RecoveryEvaluationInput(now_monotonic=10.0))

    assert context.state == "normal"
    assert context.active is False
    assert context.unavailable_ratio == 0.0
    assert context.as_runtime_context()["runtime.recovery.state"] == "normal"


def test_engine_computes_recovery_context_before_runtime_consumers() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(options={}))

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "startup_recovery"
    assert engine._runtime_context["runtime.recovery.reason"] == "startup_requested"
    assert engine._runtime_context["runtime.recovery.active"] is True
    assert engine._runtime_context["runtime.recovery.checkpoint.reason"] == "store_not_configured"
    assert "recovery.stabilization" in engine.scheduled_runtime_jobs()


def test_engine_classifies_fresh_checkpoint_differences() -> None:
    checkpoint = RuntimeCheckpoint(
        entry_id="entry-a",
        reason="unit",
        critical_entities=(
            CheckpointEntityState(
                entity_id="light.desk",
                domain="light",
                state="off",
            ),
        ),
    )
    hass = SimpleNamespace(
        states=_FakeStates({"light.desk": SimpleNamespace(state="on", attributes={})}),
        bus=_FakeBus(),
        services=_FakeServices(),
    )
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a", options={"rooms": [{"motion_sensor": "light.desk"}]}
        ),
    )
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: checkpoint)
    )

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.checkpoint.usable"] is True
    assert engine._runtime_context["runtime.recovery.checkpoint.difference_count"] == 1
    diff = engine._recovery_manager.context.checkpoint_status.differences[0]
    assert diff.entity_id == "light.desk"
    assert diff.kind == "power_restore_candidate"


def test_engine_reports_missing_checkpoint_from_loaded_store() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(entry_id="entry-a", options={}),
    )
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: None)
    )

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "startup_recovery"
    assert engine._runtime_context["runtime.recovery.checkpoint.available"] is False
    assert engine._runtime_context["runtime.recovery.checkpoint.reason"] == "missing"


def test_engine_marks_stale_checkpoint_unusable() -> None:
    checkpoint = RuntimeCheckpoint(
        entry_id="entry-a",
        reason="unit",
        created_at="2026-01-01T00:00:00+00:00",
    )
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(entry_id="entry-a", options={}),
    )
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: checkpoint)
    )

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.checkpoint.available"] is True
    assert engine._runtime_context["runtime.recovery.checkpoint.usable"] is False
    assert engine._runtime_context["runtime.recovery.checkpoint.stale"] is True
    assert engine._runtime_context["runtime.recovery.checkpoint.reason"] == "stale"


def test_engine_marks_invalid_checkpoint_unusable() -> None:
    checkpoint = RuntimeCheckpoint(
        entry_id="entry-a",
        reason="unit",
        created_at="not-a-date",
    )
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(entry_id="entry-a", options={}),
    )
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: checkpoint)
    )

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.checkpoint.available"] is True
    assert engine._runtime_context["runtime.recovery.checkpoint.usable"] is False
    assert engine._runtime_context["runtime.recovery.checkpoint.reason"] == "invalid_created_at"


def test_engine_detects_online_power_recovery_with_configured_targets() -> None:
    states = _FakeStates()
    for entity_id, state in {
        "alarm_control_panel.home": "unavailable",
        "binary_sensor.camera_motion": "off",
        "climate.boiler": "unavailable",
        "switch.camera_privacy": "unavailable",
        "switch.pump": "unavailable",
    }.items():
        states.set(entity_id, state)
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "heating": {"climate_entity": "climate.boiler"},
                "security": {
                    "security_state_entity": "alarm_control_panel.home",
                    "camera_evidence_sources": [
                        {
                            "motion_entity": "binary_sensor.camera_motion",
                            "privacy_entity": "switch.camera_privacy",
                        }
                    ],
                },
                "reactions": {
                    "configured": {
                        "pump_off": {
                            "steps": [
                                {
                                    "domain": "switch",
                                    "target": "switch.pump",
                                    "action": "switch.turn_off",
                                    "params": {"entity_id": "switch.pump"},
                                }
                            ]
                        }
                    }
                },
            },
        ),
    )
    engine._startup_recovery_pending = False

    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "power_recovery"
    assert engine._runtime_context["runtime.recovery.reason"] == "critical_entities_unavailable"
    critical_ids = {
        entity.entity_id for entity in engine._recovery_manager.context.critical_entities
    }
    assert {
        "alarm_control_panel.home",
        "binary_sensor.camera_motion",
        "climate.boiler",
        "switch.camera_privacy",
        "switch.pump",
    }.issubset(critical_ids)
    assert "recovery.stabilization" in engine.scheduled_runtime_jobs()

    states.set("alarm_control_panel.home", "disarmed")
    states.set("climate.boiler", "heat")
    states.set("switch.camera_privacy", "on")
    states.set("switch.pump", "off")
    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "recovery_settling"
    assert engine._runtime_context["runtime.recovery.reason"] == "critical_entities_restored"

    states.set("switch.pump", "unavailable")
    states.set("switch.camera_privacy", "unavailable")
    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "recovery_settling"
    assert engine._runtime_context["runtime.recovery.reason"] == "critical_entities_restored"

    states.set("alarm_control_panel.home", "unavailable")
    engine._compute_recovery_context()

    assert engine._runtime_context["runtime.recovery.state"] == "power_recovery"
    assert engine._runtime_context["runtime.recovery.reason"] == "critical_entities_flapping"


def test_engine_excludes_motion_device_class_from_recovery_ratio() -> None:
    states = _FakeStates(
        {
            "binary_sensor.camera_motion": SimpleNamespace(
                state="unavailable", attributes={"device_class": "motion"}
            ),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "security": {
                    "camera_evidence_sources": [{"motion_entity": "binary_sensor.camera_motion"}]
                },
            },
        ),
    )
    engine._startup_recovery_pending = False

    engine._compute_recovery_context()

    context = engine._recovery_manager.context
    assert context.state == "normal"
    assert context.critical_entity_count == 0
    assert context.unavailable_count == 0
    entities = {entity.entity_id: entity for entity in context.critical_entities}
    assert entities["binary_sensor.camera_motion"].device_class == "motion"
    assert entities["binary_sensor.camera_motion"].gating is False
    assert entities["binary_sensor.camera_motion"].available is False


def test_engine_tracks_missing_scoped_entities_without_global_recovery() -> None:
    states = _FakeStates(
        {
            "binary_sensor.camera_motion": SimpleNamespace(state="off", attributes={}),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "security": {
                    "camera_evidence_sources": [
                        {
                            "motion_entity": "binary_sensor.camera_motion",
                            "privacy_entity": "switch.camera_privacy",
                        }
                    ]
                },
                "reactions": {
                    "configured": {
                        "pump_off": {
                            "steps": [
                                {
                                    "domain": "switch",
                                    "target": "switch.pump",
                                    "action": "switch.turn_off",
                                    "params": {"entity_id": "switch.pump"},
                                }
                            ]
                        }
                    }
                },
            },
        ),
    )
    engine._startup_recovery_pending = False

    engine._compute_recovery_context()

    context = engine._recovery_manager.context
    assert context.state == "normal"
    assert context.critical_entity_count == 1
    assert context.unavailable_count == 0
    missing = {entity.entity_id: entity for entity in context.critical_entities}
    assert missing["switch.camera_privacy"].state == "unavailable"
    assert missing["switch.camera_privacy"].recovery_role == "tracked_only"
    assert missing["switch.camera_privacy"].gating is False
    assert missing["switch.pump"].state == "unavailable"
    assert missing["switch.pump"].recovery_role == "tracked_only"
    assert missing["switch.pump"].gating is False


def test_engine_keeps_scoped_lighting_targets_out_of_global_recovery_ratio() -> None:
    states = _FakeStates(
        {
            "binary_sensor.kitchen_presence": SimpleNamespace(
                state="off", attributes={"device_class": "occupancy"}
            ),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "rooms": [
                    {
                        "id": "cucina",
                        "occupancy_sources": ["binary_sensor.kitchen_presence"],
                    }
                ],
                "lighting_rooms": [
                    {
                        "room_id": "cucina",
                        "entity_ids": ["light.cucina"],
                    }
                ],
            },
        ),
    )
    engine._startup_recovery_pending = False

    engine._compute_recovery_context()

    context = engine._recovery_manager.context
    assert context.state == "normal"
    entities = {entity.entity_id: entity for entity in context.critical_entities}
    assert entities["binary_sensor.kitchen_presence"].gating is False
    assert entities["light.cucina"].state == "unavailable"
    assert entities["light.cucina"].recovery_role == "tracked_only"
    assert entities["light.cucina"].gating is False


@pytest.mark.asyncio
async def test_engine_suppresses_learning_snapshots_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    store = _FakeSnapshotStore()
    engine.set_snapshot_store(store)  # type: ignore[arg-type]
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    await engine._record_snapshot_if_changed(DecisionSnapshot.empty())

    assert store.appended == 0


@pytest.mark.asyncio
async def test_engine_does_not_write_runtime_checkpoint_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    writes: list[str] = []

    async def _write_checkpoint(*, reason: str) -> bool:
        writes.append(reason)
        return True

    engine.async_write_runtime_checkpoint = _write_checkpoint  # type: ignore[method-assign]
    engine._runtime_context = {
        "runtime.recovery.state": "recovery_settling",
        "runtime.recovery.active": True,
    }
    engine._pending_runtime_checkpoint_reason = "scheduled"
    engine._timed_rechecks["recovery.checkpoint.write"] = SimpleNamespace()

    await engine._update_runtime_checkpoint_after_evaluation(
        reason="test",
        checkpoint_job_due=True,
    )

    assert writes == []
    assert engine._pending_runtime_checkpoint_reason is None
    assert "recovery.checkpoint.write" not in engine._timed_rechecks


@pytest.mark.asyncio
async def test_engine_public_checkpoint_write_is_guarded_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    store = SimpleNamespace(saved=[])

    async def _save(checkpoint, *, flush: bool = False) -> None:
        store.saved.append((checkpoint, flush))

    store.async_save_checkpoint = _save
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine.set_runtime_checkpoint_store(store)  # type: ignore[arg-type]
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    assert await engine.async_write_runtime_checkpoint(reason="unit") is False
    assert store.saved == []


def test_engine_suppresses_invariants_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine.register_invariant_check(_AlwaysViolatesCheck())  # type: ignore[arg-type]
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    engine._run_invariant_checks(DecisionSnapshot.empty())

    assert engine._events_domain._pending_events == []


def test_engine_suppresses_reaction_evaluation_during_recovery_without_consuming_schedule() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    now = dt_util.now()
    reaction = ContextConditionedLightingReaction(
        reaction_id="scheduled_scene",
        room_id="studio",
        weekday=now.weekday(),
        scheduled_min=now.hour * 60 + now.minute,
        window_half_min=10,
        entity_steps=[{"entity_id": "light.studio", "action": "on", "brightness": 42}],
        context_conditions=[{"signal_name": "test_context", "state_in": ["active"]}],
    )
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "reactions": {
                    "configured": {
                        "scheduled_scene": {"reaction_type": "context_conditioned_lighting_scene"}
                    }
                }
            },
        ),
    )
    engine._reactions = [reaction]
    engine._runtime_context = {
        "runtime.recovery.state": "recovery_settling",
        "runtime.recovery.active": True,
    }
    history = [
        replace(
            DecisionSnapshot.empty(),
            context_signals={"test_context": "active"},
        )
    ]

    assert engine._dispatch_reactions(history) == []
    assert reaction.diagnostics()["last_fired_date"] is None

    engine._runtime_context = {"runtime.recovery.state": "normal", "runtime.recovery.active": False}

    assert len(engine._dispatch_reactions(history)) == 1
    assert reaction.diagnostics()["last_fired_date"] == now.date().isoformat()


def test_engine_blocks_apply_steps_before_manual_hold_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    engine._manual_hold_manager.activate_hold(
        ManualHoldScope("switch", "entity", "switch.camera_privacy"),
        ManualHoldReason(kind="external_on", source_entity="switch.camera_privacy"),
    )
    plan = ApplyPlan(
        steps=[
            ApplyStep(
                domain="switch",
                target="switch.camera_privacy",
                action="switch.turn_off",
                params={"entity_id": "switch.camera_privacy"},
            )
        ]
    )

    filtered = engine._dispatch_apply_filter(plan, DecisionSnapshot.empty())

    assert filtered.steps[0].blocked_by == "recovery:power_recovery"


def test_engine_does_not_create_camera_privacy_hold_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "security": {
                    "camera_evidence_sources": [
                        {
                            "privacy_entity": "switch.camera_privacy",
                        }
                    ]
                }
            },
        ),
    )
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    event = SimpleNamespace(
        data={
            "entity_id": "switch.camera_privacy",
            "old_state": SimpleNamespace(state="off"),
            "new_state": SimpleNamespace(state="on"),
        }
    )

    engine.handle_camera_privacy_state_changed(event)  # type: ignore[arg-type]

    assert engine._manual_hold_manager.diagnostics()["active_holds"] == []


@pytest.mark.parametrize(
    "camera_sources",
    [
        [{"privacy_entity": "switch.camera_privacy"}],
        {"camera": {"privacy_entity": "switch.camera_privacy"}},
    ],
)
def test_engine_allows_camera_privacy_policy_during_recovery_when_security_is_stable(
    camera_sources,
) -> None:
    states = _FakeStates({"switch.camera_privacy": SimpleNamespace(state="on", attributes={})})
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "security": {
                    "camera_evidence_sources": camera_sources,
                },
                "reactions": {
                    "configured": {
                        "privacy": {
                            "reaction_type": "alarm_state_action",
                            "source_template_id": "security.camera_privacy_policy",
                        }
                    }
                },
            },
        ),
    )
    step = ApplyStep(
        domain="switch",
        target="switch.camera_privacy",
        action="switch.turn_off",
        params={"entity_id": "switch.camera_privacy"},
        source="reaction:privacy",
        recovery_policy="allow_when_inputs_stable",
    )
    engine._reactions = [_FakeReactionWithId("privacy")]
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    filtered = engine._dispatch_recovery_apply_filter(
        ApplyPlan(steps=[step]),
        replace(DecisionSnapshot.empty(), security_state="armed_night"),
    )

    assert filtered.steps[0].blocked_by == ""


def test_engine_suppresses_camera_privacy_during_recovery_until_target_exists() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "security": {
                    "camera_evidence_sources": [
                        {"privacy_entity": "switch.camera_privacy"},
                    ],
                },
                "reactions": {
                    "configured": {
                        "privacy": {
                            "reaction_type": "alarm_state_action",
                            "source_template_id": "security.camera_privacy_policy",
                            "steps": [
                                {
                                    "domain": "switch",
                                    "target": "switch.camera_privacy",
                                    "action": "switch.turn_off",
                                    "params": {"entity_id": "switch.camera_privacy"},
                                }
                            ],
                        }
                    }
                },
            },
        ),
    )
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    assert engine._reaction_evaluation_suppressed_during_recovery("privacy")


def test_engine_allows_room_smart_lighting_evaluation_during_recovery_when_inputs_stable() -> None:
    states = _FakeStates(
        {
            "binary_sensor.kitchen_presence": SimpleNamespace(state="on", attributes={}),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "rooms": [
                    {
                        "room_id": "kitchen",
                        "occupancy_mode": "derived",
                        "occupancy_sources": ["binary_sensor.kitchen_presence"],
                    }
                ],
                "reactions": {
                    "configured": {
                        "kitchen_light": {
                            "reaction_type": "room_smart_lighting_assist",
                        }
                    }
                },
            },
        ),
    )
    engine._reactions = [_FakeRoomReaction("kitchen_light", "kitchen")]
    engine._runtime_context = {
        "runtime.recovery.state": "degraded_recovery",
        "runtime.recovery.active": True,
    }

    assert not engine._reaction_evaluation_suppressed_during_recovery("kitchen_light")


def test_engine_allows_room_smart_lighting_during_recovery_when_room_inputs_stable() -> None:
    states = _FakeStates(
        {
            "binary_sensor.kitchen_presence": SimpleNamespace(state="on", attributes={}),
            "light.kitchen": SimpleNamespace(state="off", attributes={}),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "rooms": [
                    {
                        "room_id": "kitchen",
                        "occupancy_mode": "derived",
                        "occupancy_sources": ["binary_sensor.kitchen_presence"],
                    }
                ],
                "reactions": {
                    "configured": {
                        "kitchen_light": {
                            "reaction_type": "room_smart_lighting_assist",
                        }
                    }
                },
            },
        ),
    )
    step = ApplyStep(
        domain="lighting",
        target="kitchen",
        action="light.turn_on",
        params={"entity_id": "light.kitchen"},
        source="reaction:kitchen_light",
        recovery_policy="allow_when_inputs_stable",
    )
    engine._reactions = [_FakeReactionWithId("kitchen_light")]
    engine._runtime_context = {
        "runtime.recovery.state": "degraded_recovery",
        "runtime.recovery.active": True,
    }

    filtered = engine._dispatch_recovery_apply_filter(
        ApplyPlan(steps=[step]),
        DecisionSnapshot.empty(),
    )

    assert filtered.steps[0].blocked_by == ""


def test_engine_blocks_room_smart_lighting_during_recovery_when_room_sensor_unavailable() -> None:
    states = _FakeStates(
        {
            "binary_sensor.kitchen_presence": SimpleNamespace(state="unavailable", attributes={}),
            "light.kitchen": SimpleNamespace(state="off", attributes={}),
        }
    )
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "rooms": [
                    {
                        "room_id": "kitchen",
                        "occupancy_mode": "derived",
                        "occupancy_sources": ["binary_sensor.kitchen_presence"],
                    }
                ],
                "reactions": {
                    "configured": {
                        "kitchen_light": {
                            "reaction_type": "room_smart_lighting_assist",
                        }
                    }
                },
            },
        ),
    )
    step = ApplyStep(
        domain="lighting",
        target="kitchen",
        action="light.turn_on",
        params={"entity_id": "light.kitchen"},
        source="reaction:kitchen_light",
        recovery_policy="allow_when_inputs_stable",
    )
    engine._reactions = [_FakeReactionWithId("kitchen_light")]
    engine._runtime_context = {
        "runtime.recovery.state": "degraded_recovery",
        "runtime.recovery.active": True,
    }

    filtered = engine._dispatch_recovery_apply_filter(
        ApplyPlan(steps=[step]),
        DecisionSnapshot.empty(),
    )

    assert filtered.steps[0].blocked_by == "recovery:degraded_recovery"


def test_engine_rejects_forged_admin_command_string_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    step = ApplyStep(
        domain="switch",
        target="switch.manual",
        action="switch.turn_off",
        params={"entity_id": "switch.manual"},
        source="admin_command:clear_hold",
        recovery_policy="allow_admin_command",
    )

    filtered = engine._dispatch_recovery_apply_filter(
        ApplyPlan(steps=[step]),
        DecisionSnapshot.empty(),
    )

    assert filtered.steps[0].blocked_by == "recovery:power_recovery"


def test_engine_allows_authoritative_admin_command_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    step = ApplyStep(
        domain="switch",
        target="switch.manual",
        action="switch.turn_off",
        params={"entity_id": "switch.manual"},
        source=admin_command_step_source(
            "clear_hold",
            command_type="manual_hold.clear",
            actor_id="ha-user-1",
            correlation_id="corr-1",
        ),
        recovery_policy="allow_admin_command",
    )

    filtered = engine._dispatch_recovery_apply_filter(
        ApplyPlan(steps=[step]),
        DecisionSnapshot.empty(),
    )

    assert filtered.steps[0].blocked_by == ""


def test_engine_does_not_create_runtime_confirmation_during_recovery() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    engine.set_runtime_confirmation_request_handler(
        lambda _request: (_ for _ in ()).throw(AssertionError("should not create request"))
    )

    handled = engine._maybe_create_runtime_confirmation_request(
        _FakeReaction(),
        [
            ApplyStep(
                domain="light",
                target="light.desk",
                action="light.turn_on",
                params={"entity_id": "light.desk"},
            )
        ],
        DecisionSnapshot.empty(),
    )

    assert handled is False


def test_engine_recovery_guard_prevents_away_from_sensor_silence() -> None:
    checkpoint = RuntimeCheckpoint(
        entry_id="entry-a",
        reason="unit",
        runtime={"snapshot": {"house_state": "working"}},
    )
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(entry_id="entry-a", options={}),
    )
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: checkpoint)
    )
    engine._runtime_context = {
        "runtime.recovery.state": "startup_recovery",
        "runtime.recovery.active": True,
    }

    state, reason = engine._recovery_guard_house_state(
        house_state="away",
        house_reason="presence_absent",
        previous_house_state="unknown",
        anyone_home=False,
        occupied_rooms=[],
    )

    assert state == "working"
    assert reason == "recovery_guard:no_away_from_sensor_silence:presence_absent"


def test_engine_recovery_guard_prefers_previous_non_away_house_state() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }

    state, _reason = engine._recovery_guard_house_state(
        house_state="away",
        house_reason="presence_absent",
        previous_house_state="home",
        anyone_home=False,
        occupied_rooms=[],
    )

    assert state == "home"


def test_engine_recovery_guard_allows_away_with_reliable_quorum_absence() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "degraded_recovery",
        "runtime.recovery.active": True,
    }

    state, reason = engine._recovery_guard_house_state(
        house_state="away",
        house_reason="no_presence",
        previous_house_state="unknown",
        anyone_home=False,
        occupied_rooms=[],
        allow_away_from_reliable_presence=True,
    )

    assert state == "away"
    assert reason == "no_presence"


def test_engine_detects_reliable_quorum_absence_for_recovery_away() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._people_domain._group_presence_trace = {
        "person:stefano": {
            "used_plugin_fallback": False,
            "fused_observation": {"state": "off", "available": True, "stale": False},
            "source_observations": [
                {"state": "off", "available": True, "stale": False},
            ],
        },
        "person:antonia": {
            "used_plugin_fallback": False,
            "fused_observation": {"state": "off", "available": True, "stale": False},
            "source_observations": [
                {"state": "off", "available": True, "stale": False},
            ],
        },
    }

    assert engine._allow_recovery_away_from_people_absence(
        options={
            "people_named": [
                {"slug": "stefano", "presence_method": "quorum", "presence_rule": "resident"},
                {"slug": "antonia", "presence_method": "quorum", "presence_rule": "resident"},
            ],
        },
        people_result=PeopleResult(
            home_people=[],
            observer_home_people=[],
            anon_home=False,
            anon_confidence=0,
            anon_source="disabled",
            anon_weight=0,
            anyone_home=False,
            people_count=0,
            people_home_list=[],
        ),
    )


def test_engine_recovery_away_requires_available_quorum_absence() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._people_domain._group_presence_trace = {
        "person:stefano": {
            "used_plugin_fallback": False,
            "fused_observation": {"state": "off", "available": False, "stale": False},
            "source_observations": [
                {"state": "off", "available": False, "stale": False},
            ],
        }
    }

    assert not engine._allow_recovery_away_from_people_absence(
        options={
            "people_named": [
                {"slug": "stefano", "presence_method": "quorum", "presence_rule": "resident"},
            ],
        },
        people_result=PeopleResult(
            home_people=[],
            observer_home_people=[],
            anon_home=False,
            anon_confidence=0,
            anon_source="disabled",
            anon_weight=0,
            anyone_home=False,
            people_count=0,
            people_home_list=[],
        ),
    )


def test_engine_restores_heating_vacation_curve_runtime_from_checkpoint() -> None:
    checkpoint = RuntimeCheckpoint(
        entry_id="entry-a",
        reason="unit",
        heating={
            "selected_branch": "vacation_curve",
            "vacation_curve_start_temp": 20.5,
            "vacation_curve_started_at": "2026-07-01T10:00:00+00:00",
        },
    )
    hass = SimpleNamespace(
        states=_FakeStates(
            {
                "climate.boiler": SimpleNamespace(
                    state="heat",
                    attributes={"temperature": 18.0},
                )
            }
        ),
        bus=_FakeBus(),
        services=_FakeServices(),
    )
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine.set_runtime_checkpoint_store(
        SimpleNamespace(checkpoint_for_entry=lambda _entry_id: checkpoint)
    )

    engine._heating_domain.compute_policy(
        house_state="vacation",
        heating_cfg={
            "climate_entity": "climate.boiler",
            "override_branches": {
                "vacation": {
                    "branch": "vacation_curve",
                    "vacation_ramp_down_h": 8,
                    "vacation_ramp_up_h": 8,
                    "vacation_min_temp": 16,
                    "vacation_comfort_temp": 20,
                    "vacation_min_total_hours_for_ramp": 24,
                }
            },
        },
        state=CanonicalState(),
        events=engine._events_domain,
        schedule_recheck=lambda **_kwargs: None,
    )

    trace = engine._heating_domain.diagnostics()
    assert trace["selected_branch"] == "vacation_curve"
    assert trace["vacation_curve_start_temp"] == 20.5
    assert trace["vacation_curve_started_at"] == "2026-07-01T10:00:00+00:00"


def test_engine_emits_security_unavailable_mismatch_during_recovery_once() -> None:
    states = _FakeStates()
    states.set("alarm_control_panel.home", "unavailable")
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    engine._runtime_context = {
        "runtime.recovery.state": "power_recovery",
        "runtime.recovery.active": True,
    }
    options = {
        "security": {
            "enabled": True,
            "security_state_entity": "alarm_control_panel.home",
        }
    }

    engine._queue_security_state_unavailable_recovery_event(
        options=options,
        security_state="unknown",
        security_reason="unavailable",
    )
    engine._queue_security_state_unavailable_recovery_event(
        options=options,
        security_state="unknown",
        security_reason="unavailable",
    )

    pending = engine._events_domain._pending_events
    assert len(pending) == 1
    assert pending[0].type == "security.mismatch"
    assert pending[0].key == "security.mismatch.security_state_unavailable"
    assert pending[0].context["subtype"] == "security_state_unavailable"


def test_engine_queues_recovery_lifecycle_events_for_transitions() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))

    engine._queue_recovery_transition_events(
        RecoveryContext(state="power_recovery", reason="critical_entities_unavailable"),
        RecoveryContext(state="recovery_settling", reason="critical_entities_restored"),
    )

    assert [event.type for event in engine._events_domain._pending_events] == [
        "system.recovery_power_restored",
        "system.recovery_stabilization_started",
    ]


def test_engine_records_recovery_lifecycle_events_in_observability() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))

    engine._queue_recovery_transition_events(
        RecoveryContext(state="normal", reason="normal"),
        RecoveryContext(state="power_recovery", reason="critical_entities_unavailable"),
    )

    events = engine.diagnostics()["observability"]["recent_events"]
    assert [event["category"] for event in events] == ["system"]
    assert [event["reason_code"] for event in events] == ["recovery_power_outage_suspected"]
    assert events[0]["object_links"] == [
        {"kind": "recovery", "id": "system.recovery_power_outage_suspected"}
    ]


def test_engine_queues_checkpoint_invalid_event_once_per_invalid_checkpoint() -> None:
    hass = SimpleNamespace(states=_FakeStates(), bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(hass=hass, entry=SimpleNamespace(entry_id="entry-a", options={}))
    status = CheckpointRecoveryStatus(
        available=True,
        usable=False,
        stale=True,
        checkpoint_id="checkpoint.one",
        reason="stale",
        age_s=3600,
    )

    engine._queue_checkpoint_invalid_event(status)
    engine._queue_checkpoint_invalid_event(status)

    pending = engine._events_domain._pending_events
    assert len(pending) == 1
    assert pending[0].type == "system.recovery_checkpoint_invalid"
    assert pending[0].context["checkpoint"]["reason"] == "stale"


def test_recovery_manager_enters_startup_recovery_on_startup_request() -> None:
    manager = RecoveryManager(
        RecoveryConfig(startup_stabilization_s=120.0, power_restore_stabilization_s=60.0)
    )

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=100.0,
            now_utc="2026-07-01T10:00:00+00:00",
            startup_requested=True,
        )
    )

    assert context.state == "startup_recovery"
    assert context.reason == "startup_requested"
    assert context.active is True
    assert context.started_at_monotonic == 100.0
    assert context.started_at == "2026-07-01T10:00:00+00:00"
    assert context.stabilization_deadline_at == "2026-07-01T10:02:00+00:00"
    assert context.parent_state == "startup_recovery"
    assert context.stabilization_deadline_monotonic == 220.0


def test_recovery_manager_enters_power_recovery_when_unavailable_ratio_crosses_threshold() -> None:
    manager = RecoveryManager(RecoveryConfig(critical_entity_unavailable_ratio=0.35))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=10.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("light.b", "unknown"),
                _entity("switch.c", "on"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    assert context.state == "power_recovery"
    assert context.reason == "critical_entities_unavailable"
    assert context.unavailable_count == 2
    assert context.critical_entity_count == 4
    assert context.unavailable_ratio == 0.5


def test_recovery_manager_ignores_tracked_only_entities_in_ratio() -> None:
    manager = RecoveryManager(RecoveryConfig(critical_entity_unavailable_ratio=0.35))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=10.0,
            critical_entities=(
                _entity("binary_sensor.cam_motion", "unavailable", device_class="motion"),
                _entity("binary_sensor.hall_occupancy", "unavailable", device_class="occupancy"),
                _entity("binary_sensor.room_presence", "unavailable", device_class="presence"),
                _entity("light.a", "on"),
                _entity("switch.c", "on"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    assert context.state == "normal"
    assert context.unavailable_count == 0
    assert context.critical_entity_count == 3
    assert context.unavailable_ratio == 0.0
    assert {entity.entity_id for entity in context.critical_entities} == {
        "binary_sensor.cam_motion",
        "binary_sensor.hall_occupancy",
        "binary_sensor.room_presence",
        "light.a",
        "switch.c",
        "alarm_control_panel.home",
    }


def test_recovery_manager_still_gates_on_non_tracked_only_unavailable() -> None:
    manager = RecoveryManager(RecoveryConfig(critical_entity_unavailable_ratio=0.35))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=10.0,
            critical_entities=(
                _entity("binary_sensor.cam_motion", "unavailable", device_class="motion"),
                _entity("light.a", "unavailable"),
                _entity("switch.c", "on"),
            ),
        )
    )

    assert context.state == "power_recovery"
    assert context.unavailable_count == 1
    assert context.critical_entity_count == 2
    assert context.unavailable_ratio == 0.5


def test_recovery_manager_stays_normal_below_unavailable_threshold() -> None:
    manager = RecoveryManager(RecoveryConfig(critical_entity_unavailable_ratio=0.35))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=10.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("light.b", "on"),
                _entity("switch.c", "on"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    assert context.state == "normal"
    assert context.unavailable_ratio == 0.25


def test_recovery_manager_enters_degraded_after_stabilization_window_elapsed() -> None:
    manager = RecoveryManager(
        RecoveryConfig(critical_entity_unavailable_ratio=0.5, power_restore_stabilization_s=60.0)
    )
    entities = (
        _entity("light.a", "unavailable"),
        _entity("switch.b", "unavailable"),
        _entity("alarm_control_panel.home", "disarmed"),
    )
    manager.evaluate(RecoveryEvaluationInput(now_monotonic=100.0, critical_entities=entities))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=161.0,
            now_utc="2026-07-01T10:03:00+00:00",
            critical_entities=entities,
        )
    )

    assert context.state == "degraded_recovery"
    assert context.reason == "degraded_timeout"
    assert context.stabilization_deadline_monotonic is None
    assert context.degraded_started_at == "2026-07-01T10:03:00+00:00"
    assert context.degraded_timeout_at == "2026-07-01T10:13:00+00:00"


def test_engine_schedules_degraded_timeout_job() -> None:
    states = _FakeStates()
    for entity_id in ("input_boolean.a", "input_boolean.b", "input_boolean.c"):
        states.set(entity_id, "unavailable")
    hass = SimpleNamespace(states=states, bus=_FakeBus(), services=_FakeServices())
    engine = HeimaEngine(
        hass=hass,
        entry=SimpleNamespace(
            entry_id="entry-a",
            options={
                "house_signals": {
                    "vacation_mode": "input_boolean.a",
                    "guest_mode": "input_boolean.b",
                    "sleep_window": "input_boolean.c",
                }
            },
        ),
    )
    engine._startup_recovery_pending = False
    engine._recovery_manager = RecoveryManager(
        RecoveryConfig(critical_entity_unavailable_ratio=0.35, power_restore_stabilization_s=0.0)
    )

    engine._compute_recovery_context()
    engine._compute_recovery_context()

    assert "recovery.degraded_timeout" in engine.scheduled_runtime_jobs()


def test_recovery_manager_moves_to_settling_then_normal_after_stable_snapshot() -> None:
    manager = RecoveryManager(
        RecoveryConfig(critical_entity_unavailable_ratio=0.5, power_restore_stabilization_s=60.0)
    )
    manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=100.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("switch.b", "unavailable"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    settling = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=120.0,
            critical_entities=(
                _entity("light.a", "on"),
                _entity("switch.b", "off"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )
    assert settling.state == "recovery_settling"
    assert settling.reason == "critical_entities_restored"
    assert settling.stabilization_deadline_monotonic == 180.0

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=181.0,
            critical_entities=(
                _entity("light.a", "on"),
                _entity("switch.b", "off"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
            stable_snapshot_available=True,
        )
    )
    assert context.state == "normal"
    assert context.reason == "stabilized"
    assert context.active is False


def test_recovery_manager_settling_reverts_on_flapping() -> None:
    manager = RecoveryManager(
        RecoveryConfig(critical_entity_unavailable_ratio=0.5, power_restore_stabilization_s=60.0)
    )
    manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=100.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("switch.b", "unavailable"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )
    manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=120.0,
            critical_entities=(
                _entity("light.a", "on"),
                _entity("switch.b", "off"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=130.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("switch.b", "unavailable"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )

    assert context.state == "power_recovery"
    assert context.reason == "critical_entities_flapping"
    assert context.settling_started_at_monotonic is None


def test_recovery_manager_does_not_exit_settling_while_reconciliation_pending() -> None:
    manager = RecoveryManager(
        RecoveryConfig(critical_entity_unavailable_ratio=0.5, power_restore_stabilization_s=60.0)
    )
    manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=100.0,
            critical_entities=(
                _entity("light.a", "unavailable"),
                _entity("switch.b", "unavailable"),
                _entity("alarm_control_panel.home", "disarmed"),
            ),
        )
    )
    available = (
        _entity("light.a", "on"),
        _entity("switch.b", "off"),
        _entity("alarm_control_panel.home", "disarmed"),
    )
    manager.evaluate(RecoveryEvaluationInput(now_monotonic=120.0, critical_entities=available))

    context = manager.evaluate(
        RecoveryEvaluationInput(
            now_monotonic=181.0,
            critical_entities=available,
            stable_snapshot_available=True,
            reconciliation_pending=True,
        )
    )

    assert context.state == "recovery_settling"
    assert context.reason == "critical_entities_restored"
    assert context.reconciliation_pending is True
