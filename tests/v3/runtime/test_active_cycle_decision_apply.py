"""Decision, apply, confirmation and hold phases through the HA read ports."""

import asyncio
import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from sqlite3 import connect
from threading import Event
from types import SimpleNamespace

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha.active_cycle import (
    HAActiveCycle,
)
from custom_components.heima.v3.adapters.ha.control_context_ingress import (
    HAControlContextIngress,
)
from custom_components.heima.v3.adapters.ha.diagnostics import _divergence_holds
from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.payloads import (
    PayloadErrorCode,
    PayloadValidationError,
)
from custom_components.heima.v3.contracts.timing import LearnedWindow, Window
from custom_components.heima.v3.runtime import (
    active_cycle_execution,
    divergence_hold_event,
)
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
)
from custom_components.heima.v3.runtime.clock import ClockComparison
from custom_components.heima.v3.runtime.divergence_hold import (
    ConfirmedChannelTarget,
    facet_fingerprint,
)
from custom_components.heima.v3.runtime.event_claim_admission import EventClaimAdmission
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
)
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from custom_components.heima.v3.runtime.routine_continuation import (
    RoutineContinuationOwner,
)
from custom_components.heima.v3.runtime.routine_decision import (
    RoutineEvaluation,
    RoutineMember,
    StateTransitionInput,
    load_routine_plans,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import (
    QueueAttemptBatchWrite,
)
from tests.v3.support.active_cycle_writer import drain, run_cycle, settle_writes
from tests.v3.support.first_start_builders import (
    make_change_set,
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
)
from tests.v3.support.no_bus_control import NoBusControlIngress, call_service_event


@pytest.mark.spec("CA4-202/S8")
@pytest.mark.spec("CA4-202/S15")
def test_open_activation_waits_for_trigger_recovery_then_reuses_id():
    from custom_components.heima.v3.contracts.location import Location
    from custom_components.heima.v3.runtime.routine_decision import RoutinePlan

    room = Location("room", room_id="lab")
    plan = RoutinePlan(
        "routine",
        "routine.actuation_bundle",
        "1",
        room,
        "absent",
        "present",
        Location("casa"),
        (RoutineMember("lamp", "on_off", True),),
        "plan",
    )

    def fact(value, available=True):
        return SimpleNamespace(
            value=value,
            how=SimpleNamespace(
                available=available,
                source=SimpleNamespace(configuration_fingerprint="same", route_fingerprint="same"),
            ),
        )

    owner_state = RoutineContinuationOwner()
    recorded = []
    snapshots = (
        (fact("absent"), fact("present"), fact("present"), fact("absent")),
        (
            fact("present"),
            fact("present", False),
            fact("present", False),
            fact("absent"),
        ),
        (fact("present", False), fact("present"), fact("present"), fact("absent")),
        (fact("present"), fact("present"), fact("present"), fact("present")),
    )
    owner = SimpleNamespace(
        _routine_plans=(plan,),
        _routine_continuation=owner_state,
        _continuation_signature=lambda plan, snapshot: (
            snapshot.semantic_claims[plan.guard_key].value,
            snapshot.semantic_claims[plan.guard_key].how.available,
        ),
        _record_evaluation=lambda ctx, evaluation, activation_id, admission, codes, failed: (
            recorded.append((evaluation.outcome, activation_id, admission))
        ),
    )
    owner._admit_evaluation = lambda ctx, snapshot, evaluation, conflicts, held, override: (
        (override, "admitted", set(), ())
        if evaluation.outcome == "eligible"
        else (override, "not_reached", set(), ())
    )
    for index, (previous, current, trigger, guard) in enumerate(snapshots):
        snapshot = SimpleNamespace(
            snapshot_id=f"snapshot-{index}",
            reaction_authority_view=SimpleNamespace(
                active_modes=(("routine", "generation", "automatic"),)
            ),
            semantic_claims={plan.trigger_key: trigger, plan.guard_key: guard},
            state_transition_inputs=(StateTransitionInput(plan.trigger_key, previous, current),),
            hold_admission_view=SimpleNamespace(entries=()),
        )
        owner._decision_snapshot = lambda ctx, hold, snapshot=snapshot: snapshot
        active_cycle_execution.ActiveCycleExecutionOwner._decision_phase(owner, None, None)
    assert recorded[0][0] == "guards_unsatisfied"
    assert recorded[0][1]
    assert recorded[1][0] == "abstained"
    assert recorded[1][2] == "not_reached"
    assert recorded[2] == ("guards_unsatisfied", recorded[0][1], "not_reached")
    assert recorded[3] == ("eligible", recorded[0][1], "admitted")
    assert owner_state.get("routine", "generation") is None


@pytest.mark.spec("CA4-202/S11")
def test_notification_only_continuation_retires_without_admission(monkeypatch):
    from custom_components.heima.v3.contracts.location import Location
    from custom_components.heima.v3.runtime.routine_decision import RoutinePlan

    plan = RoutinePlan(
        "routine",
        "routine.actuation_bundle",
        "1",
        Location("room", room_id="lab"),
        "absent",
        "present",
        Location("casa"),
        (RoutineMember("lamp", "on_off", True),),
        "plan",
    )
    continuation = RoutineContinuationOwner()
    continuation.open("routine", "generation", "activation", (False,))
    snapshot = SimpleNamespace(
        snapshot_id="snapshot",
        reaction_authority_view=SimpleNamespace(
            active_modes=(("routine", "generation", "notification_only"),)
        ),
        semantic_claims={
            plan.trigger_key: SimpleNamespace(value="present", how=SimpleNamespace(available=True))
        },
        state_transition_inputs=(),
        hold_admission_view=SimpleNamespace(entries=()),
    )
    recorded = []
    owner = SimpleNamespace(
        _routine_plans=(plan,),
        _routine_continuation=continuation,
        _decision_snapshot=lambda ctx, hold: snapshot,
        _continuation_signature=lambda plan, snapshot: (True,),
        _admit_evaluation=lambda *args: ("activation", "not_reached", set(), ()),
        _record_evaluation=lambda ctx, evaluation, activation, admission, codes, failed: (
            recorded.append((evaluation.mode, activation, admission))
        ),
    )
    monkeypatch.setattr(
        active_cycle_execution,
        "evaluate_routine",
        lambda plan, snapshot, *, delayed_ready=False, continuation=False: RoutineEvaluation(
            plan,
            "generation",
            "notification_only",
            "snapshot",
            "eligible",
            (),
            (),
            (),
            True,
        ),
    )
    active_cycle_execution.ActiveCycleExecutionOwner._decision_phase(owner, None, None)
    assert recorded == [("notification_only", "activation", "not_reached")]
    assert continuation.get("routine", "generation") is None


def test_two_eligible_reactions_on_one_channel_are_both_blocked(monkeypatch):
    """The entry and due vacancy claims cannot select a winner by iteration order."""
    change_set = routine_change_set(power=True)
    registry = stage_first_start_change_set(change_set, area_names={}, states=sample_states())
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    entry = load_routine_plans(preview.records[3])[0]
    vacancy = replace(
        entry,
        reaction_id="vacancy",
        trigger_from="present",
        trigger_to="absent",
        members=(RoutineMember("lamp", "on_off", False),),
        delay_window=LearnedWindow(Window(60), "occupancy", entry.subject, Window(60), Window(60)),
        delay_permission_id="light_state.power_off.room_vacancy_return_delay.v1",
    )
    snapshot = SimpleNamespace(
        snapshot_id="snapshot",
        hold_admission_view=SimpleNamespace(entries=()),
        reaction_authority_view=SimpleNamespace(
            active_modes=((entry.reaction_id, "generation-" + entry.reaction_id, "automatic"),)
        ),
    )
    recorded = []
    owner = SimpleNamespace(
        _routine_plans=(entry, vacancy),
        _decision_snapshot=lambda ctx, hold_view: snapshot,
        _delayed_candidate=lambda plan, frozen: "due" if plan is vacancy else None,
        _interruption_closed=True,
        _light_service=object(),
        _preview=preview,
        _normalizer=SimpleNamespace(snapshot=lambda *key: None),
        _apply=SimpleNamespace(has_pending=lambda key: False),
        _current_delay_permission=lambda plan: True,
        _routine_delay=SimpleNamespace(veto=lambda *args: None),
        _routine_continuation=SimpleNamespace(get=lambda *args: None, open=lambda *args: None),
        _continuation_signature=lambda plan, frozen: (),
        _delay_signature=lambda plan, frozen: (),
        _record_evaluation=lambda ctx, evaluation, activation, admission, codes, _: recorded.append(
            (evaluation.plan.reaction_id, admission, codes)
        ),
    )
    owner._admit_evaluation = lambda *args: (
        active_cycle_execution.ActiveCycleExecutionOwner._admit_evaluation(owner, *args)
    )
    monkeypatch.setattr(
        active_cycle_execution,
        "evaluate_routine",
        lambda plan, frozen, *, delayed_ready=False, continuation=False: RoutineEvaluation(
            plan,
            "generation-" + plan.reaction_id,
            "automatic",
            "snapshot",
            "eligible",
            (),
            (),
            (),
            True,
        ),
    )
    active_cycle_execution.ActiveCycleExecutionOwner._decision_phase(owner, None, None)
    assert {reaction for reaction, _, _ in recorded} == {
        entry.reaction_id,
        vacancy.reaction_id,
    }
    assert all(
        admission == "blocked" and "command_ownership_unavailable" in codes
        for _, admission, codes in recorded
    )


@pytest.mark.asyncio
async def test_entry_and_vacancy_reactions_share_channel_without_cycle_failure(
    tmp_path,
):
    path = tmp_path / "two-reactions.sqlite3"
    runtime = await start_ha_runtime(path)
    change_set = routine_change_set(power=True)
    entry = next(x for x in change_set["edits"] if x["object_kind"] == "reaction")
    vacancy = deepcopy(entry)
    vacancy["object_id"] = "vacancy_off"
    vacancy["payload"]["reaction_id"] = "vacancy_off"
    vacancy["payload"]["display_name"] = "Vacancy lights"
    vacancy["payload"]["canonical_descriptor_configuration"]["trigger"]["from_value"] = "present"
    vacancy["payload"]["canonical_descriptor_configuration"]["trigger"]["to_value"] = "absent"
    vacancy["payload"]["canonical_descriptor_configuration"]["bundle"][0]["parameters"]["power"] = (
        False
    )
    vacancy["payload"]["canonical_descriptor_configuration"]["timing_path_id"] = (
        "room_vacancy_return_delay"
    )
    vacancy["payload"]["canonical_descriptor_configuration"].update(
        minimum_delay_seconds=60, seed_delay_seconds=60, maximum_delay_seconds=60
    )
    change_set["edits"].append(vacancy)
    change_set["edits"].sort(key=lambda x: (x["owner_layer"], x["object_kind"], x["object_id"]))
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="two-reaction-install",
        change_set_fingerprint="two-reaction-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    authority = await runtime.frozen_reaction_authority()
    approved = freeze_reaction_authority(
        tuple(
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            )
            for reaction_id, generation_id, _ in authority.active_modes
        ),
        authority.layer5_generation_fingerprint,
    )

    async def approved_authority():
        return approved

    runtime.frozen_reaction_authority = approved_authority

    class Services:
        def __init__(self):
            self.calls = []

        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            self.calls.append((domain, service, data))
            states.get("light.lamp").state = "on" if service == "turn_on" else "off"

    services = Services()
    owner = HAActiveCycle(
        SimpleNamespace(
            states=states,
            services=services,
            loop=asyncio.get_running_loop(),
            is_running=True,
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        assert {plan.reaction_id for plan in owner._routine_plans} == {
            "living_lights",
            "vacancy_off",
        }
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        if owner._task is not None:
            await drain(owner)
        assert services.calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        states.get("binary_sensor.motion").state = "off"
        states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
        await run_cycle(owner)
        with connect(path) as connection:
            decisions = [
                json.loads(blob)["fact"]["value"]["reaction_id"]
                for (blob,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if json.loads(blob)["fact"]["fact_type"].startswith("reaction.decision.")
            ]
        assert {"living_lights", "vacancy_off"} <= set(decisions)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.parametrize("missing", ["window", "permission", "single_member"])
def test_delay_permission_requires_all_three_staged_conditions(missing):
    change_set = routine_change_set(maximum=60)
    registry = stage_first_start_change_set(change_set, area_names={}, states=sample_states())
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    plan = load_routine_plans(preview.records[3])[0]
    if missing == "window":
        plan = replace(plan, delay_window=None)
    elif missing == "permission":
        plan = replace(plan, delay_permission_id=None)
    else:
        plan = replace(plan, members=(*plan.members, RoutineMember("lamp", "on_off", False)))
    fake_owner = SimpleNamespace(_preview=preview)
    assert not active_cycle_execution.ActiveCycleExecutionOwner._current_delay_permission(
        fake_owner, plan
    )


@pytest.mark.asyncio
@pytest.mark.spec("CA4-195/S1")
@pytest.mark.spec("CA4-195/S2")
@pytest.mark.spec("CA4-195/S5")
@pytest.mark.parametrize(
    "permission_case",
    [
        "valid",
        "withdrawn",
        "translation_unavailable",
        "guardless",
        "bound_absent",
        "hold_then_release",
    ],
)
async def test_vacancy_due_rechecks_permission_before_power_off(
    tmp_path, monkeypatch, permission_case
):
    path = tmp_path / "vacancy.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(maximum=60)
    if permission_case in ("guardless", "hold_then_release"):
        profile = next(
            item for item in change_set["edits"] if item["object_kind"] == "guard_profile"
        )
        profile["payload"]["bindings"] = []
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="vacancy-install",
        change_set_fingerprint="vacancy-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view

    class Services:
        def __init__(self):
            self.calls = []

        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            self.calls.append((domain, service, data))
            states.get("light.lamp").state = "off"

    services = Services()
    hass = SimpleNamespace(
        states=states,
        services=services,
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    hold_state = {"active": False}
    if permission_case == "hold_then_release":
        original_view = owner.hold_admission_view()
        held_view = replace(
            original_view,
            entries=(SimpleNamespace(key=("lamp", "on_off")),),
            fingerprint="held-view",
        )
        monkeypatch.setattr(
            owner._holds,
            "view",
            lambda: held_view if hold_state["active"] else original_view,
        )
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        states.get("light.lamp").state = "on"
        if permission_case == "withdrawn":
            owner._routine_plans = (
                replace(owner._routine_plans[0], delay_permission_id="withdrawn"),
            )
        elif permission_case == "translation_unavailable":

            def no_translation(*args):
                raise ValueError("translation unavailable")

            monkeypatch.setattr(active_cycle_execution, "translate_light_state", no_translation)
        monkeypatch.setattr(
            owner._routine_delay,
            "observe",
            lambda *args, **kwargs: "due-action" if not services.calls else None,
        )
        if permission_case == "hold_then_release":
            hold_state["active"] = True
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "off"
            states.get(entity_id).last_reported = datetime.now(UTC)
        states.get("binary_sensor.casa_motion").state = (
            "off" if permission_case in ("guardless", "bound_absent", "hold_then_release") else "on"
        )
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        if permission_case == "hold_then_release":
            assert services.calls == []
            hold_state["active"] = False
            await run_cycle(owner)
            await asyncio.sleep(0.12)
            if owner._task is not None:
                await drain(owner)
        assert services.calls == (
            [("light", "turn_off", {"entity_id": "light.lamp"})]
            if permission_case in ("valid", "guardless", "hold_then_release")
            else []
        )
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        decisions = [
            fact["value"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"].startswith("reaction.decision.")
        ]
        if permission_case in ("valid", "guardless", "hold_then_release"):
            assert sum(item["admission"] == "admitted" for item in decisions) == 1
        else:
            assert decisions[-1]["admission"] == (
                "not_reached" if permission_case == "bound_absent" else "blocked"
            )
        if permission_case in ("withdrawn", "translation_unavailable"):
            assert "actuator_capability_unavailable" in decisions[-1]["admission_suppression_codes"]
        if permission_case == "bound_absent":
            assert decisions[-1]["outcome"] in ("guards_unsatisfied", "abstained")
    finally:
        await owner.aclose()
        await runtime.aclose()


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
async def test_committed_revoke_with_failed_reload_blocks_next_cycle(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.AUTHORITY_RELOAD_RETRY_SECONDS",
        0,
        raising=False,
    )
    runtime = await start_ha_runtime(tmp_path / "reload-revoke.sqlite3")
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="reload-revoke-install",
        change_set_fingerprint="reload-revoke-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    reaction_id, generation_id, _ = (await runtime.frozen_reaction_authority()).active_modes[0]
    promotion = await runtime.command_reaction_authority(
        ReactionAuthorityRequest(
            "promote", "reload-promote", "promotion", "admin", reaction_id, generation_id, None
        ),
        is_admin=True,
    )
    assert promotion.outcome == "applied"
    assert (await runtime.frozen_reaction_authority()).active_modes[0][2] == (
        "authorized_awaiting_household_consent"
    )
    runtime._reaction_authorities = (
        (
            ReactionIdentity(reaction_id, generation_id, True),
            ReactionAuthorityState(promotion.resulting_ref, True, True, "resident"),
        ),
    )
    calls = []

    class Services:
        async def async_call(self, domain, service, data, **kwargs):
            calls.append((domain, service, data))

    owner = HAActiveCycle(
        SimpleNamespace(
            states=states, services=Services(), loop=asyncio.get_running_loop(), is_running=True
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        original_reload = runtime._reload_reaction_authorities_locked

        failures = 0

        async def failed_reload():
            nonlocal failures
            failures += 1
            if failures <= 2:
                raise RuntimeError("read failed")
            await original_reload()

        monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", failed_reload)
        revision = runtime.reaction_authority_revision
        notified = []
        runtime.listen_reaction_authority(lambda: notified.append(True))
        revoke = await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "disable",
                "reload-disable",
                "revocation",
                "admin",
                reaction_id,
                generation_id,
                promotion.resulting_ref,
            ),
            is_admin=True,
        )
        assert revoke.outcome == "applied"
        assert runtime.reaction_authority_revision == revision + 1
        assert notified
        assert (await runtime.frozen_reaction_authority()).active_modes == (
            (reaction_id, generation_id, "notification_only"),
        )
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        assert calls == []
        assert runtime._authority_reload_task is not None
        await asyncio.wait_for(runtime._authority_reload_task, 3)
        assert failures == 3
        assert runtime._reaction_authority_dirty is False
        assert runtime.reaction_authority_revision == revision + 2
        assert len(notified) == 2
        initial_logs = [
            record
            for record in caplog.records
            if record.message == "Reaction authority projection unavailable after commit"
        ]
        retry_logs = [
            record
            for record in caplog.records
            if record.message == "Reaction authority projection reload remains pending"
        ]
        assert len(initial_logs) == len(retry_logs) == 1
        assert initial_logs[0].exc_info is not None
        assert retry_logs[0].exc_info is None
        assert (await runtime.frozen_reaction_authority()).active_modes[0][2] != "automatic"
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_committed_composition_publishes_fail_closed_after_reload_error(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.AUTHORITY_RELOAD_RETRY_SECONDS",
        0,
        raising=False,
    )
    runtime = await start_ha_runtime(tmp_path / "reload-composition.sqlite3")
    states = sample_states()
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    original_reload = runtime._reload_reaction_authorities_locked
    reads = 0

    async def failing_once():
        nonlocal reads
        reads += 1
        if reads == 1:
            raise RuntimeError("read failed")
        await original_reload()

    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", failing_once)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="reload-composition-install",
            change_set_fingerprint="reload-composition-edit",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition is not None
        assert runtime._reaction_authority_dirty
        reaction_id, generation_id, mode = (await runtime.frozen_reaction_authority()).active_modes[
            0
        ]
        assert mode == "notification_only"
        assert generation_id.startswith("reaction-config-")
        with connect(tmp_path / "reload-composition.sqlite3") as connection:
            assert connection.execute(
                "SELECT initial_configuration_generation_id FROM reaction_roots_v1 "
                "WHERE reaction_id = ?",
                (reaction_id,),
            ).fetchone() == (generation_id,)
        assert runtime._authority_reload_task is not None
        await asyncio.wait_for(runtime._authority_reload_task, 3)
        assert reads == 2
        assert runtime._reaction_authority_dirty is False
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_revoke_reload_keeps_committed_authority_fail_closed(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "cancel-revoke.sqlite3")
    states = sample_states()
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="cancel-install",
        change_set_fingerprint="cancel-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    reaction_id, generation_id, _ = (await runtime.frozen_reaction_authority()).active_modes[0]
    promotion = await runtime.command_reaction_authority(
        ReactionAuthorityRequest(
            "promote", "cancel-promote", "promotion", "admin", reaction_id, generation_id, None
        ),
        is_admin=True,
    )
    assert promotion.outcome == "applied"
    original_reload = runtime._reload_reaction_authorities_locked
    reads = 0

    async def cancel_once():
        nonlocal reads
        reads += 1
        if reads == 1:
            raise asyncio.CancelledError()
        await original_reload()

    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", cancel_once)
    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.AUTHORITY_RELOAD_RETRY_SECONDS",
        0,
        raising=False,
    )
    revision = runtime.reaction_authority_revision
    notified = []
    runtime.listen_reaction_authority(lambda: notified.append(True))
    try:
        with pytest.raises(asyncio.CancelledError):
            await runtime.command_reaction_authority(
                ReactionAuthorityRequest(
                    "disable",
                    "cancel-disable",
                    "revocation",
                    "admin",
                    reaction_id,
                    generation_id,
                    promotion.resulting_ref,
                ),
                is_admin=True,
            )
        assert runtime._reaction_authority_dirty
        assert runtime.reaction_authority_revision == revision + 1
        assert len(notified) == 1
        assert (await runtime.frozen_reaction_authority()).active_modes == (
            (reaction_id, generation_id, "notification_only"),
        )
        assert runtime._authority_reload_task is not None
        await asyncio.wait_for(runtime._authority_reload_task, 3)
        assert reads == 2
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_composition_reload_publishes_committed_image(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "cancel-composition.sqlite3")
    states = sample_states()
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    original_reload = runtime._reload_reaction_authorities_locked
    reads = 0

    async def cancel_once():
        nonlocal reads
        reads += 1
        if reads == 1:
            raise asyncio.CancelledError()
        await original_reload()

    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", cancel_once)
    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.AUTHORITY_RELOAD_RETRY_SECONDS",
        0,
        raising=False,
    )
    try:
        with pytest.raises(asyncio.CancelledError):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin",
                operation_id="cancel-composition-install",
                change_set_fingerprint="cancel-composition-edit",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
        assert runtime.active_composition is not None
        assert runtime.active_composition.registry == preview.registry
        assert runtime._reaction_authority_dirty
        assert all(
            mode == "notification_only"
            for _, _, mode in (await runtime.frozen_reaction_authority()).active_modes
        )
        assert runtime._authority_reload_task is not None
        await asyncio.wait_for(runtime._authority_reload_task, 3)
        assert reads == 2
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_shutdown_prevents_concurrent_failed_reload_retry(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "close-reload.sqlite3")
    entered = asyncio.Event()
    release = asyncio.Event()

    async def delayed_failure():
        entered.set()
        await release.wait()
        raise asyncio.CancelledError()

    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", delayed_failure)
    reload_task = asyncio.create_task(runtime._reload_after_commit())
    try:
        await entered.wait()
        close_task = asyncio.create_task(runtime.aclose())
        await asyncio.sleep(0)
        release.set()
        assert isinstance(await reload_task, asyncio.CancelledError)
        await close_task
        assert runtime._reaction_authority_dirty
        assert runtime._authority_reload_task is None
    finally:
        release.set()
        if not close_task.done():
            await close_task


@pytest.mark.asyncio
async def test_authority_retry_stops_after_success(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "retry-stop.sqlite3")
    runtime._reaction_authority_dirty = True
    sleeps = []
    original_sleep = asyncio.sleep

    async def tracked_sleep(seconds):
        sleeps.append(seconds)
        await original_sleep(0)

    async def successful_reload():
        return None

    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.asyncio.sleep", tracked_sleep
    )
    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", successful_reload)
    try:
        await runtime._retry_authority_reload()
        assert sleeps == [5]
        assert runtime._reaction_authority_dirty is False
        assert await runtime._reload_after_commit() is None
        assert runtime._reaction_authority_dirty is False
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_authority_retry_skips_projection_cleared_by_another_writer(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "retry-cleared.sqlite3")
    runtime._reaction_authority_dirty = True
    entered = asyncio.Event()
    release = asyncio.Event()
    reads = 0

    async def paused_sleep(_seconds):
        entered.set()
        await release.wait()

    async def unexpected_reload():
        nonlocal reads
        reads += 1

    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.startup_runtime.asyncio.sleep", paused_sleep
    )
    monkeypatch.setattr(runtime, "_reload_reaction_authorities_locked", unexpected_reload)
    retry = asyncio.create_task(runtime._retry_authority_reload())
    try:
        await entered.wait()
        runtime._reaction_authority_dirty = False
        release.set()
        await retry
        assert reads == 0
        assert runtime.reaction_authority_revision == 0
    finally:
        release.set()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_routine_decision_uses_room_transition_and_casa_guard(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="routine-decision-install",
        change_set_fingerprint="routine-decision-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        decisions = [
            fact["value"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"].startswith("reaction.decision.")
        ]
        assert [item["outcome"] for item in decisions][-2:] == [
            "eligible",
            "not_triggered",
        ]
        assert all(item["execution_mode"] == "notification_only" for item in decisions)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_routine_cycle_completes_while_writer_host_is_held(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "routine-host-held.sqlite3")
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="routine-host-held-install",
        change_set_fingerprint="routine-host-held-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        assert owner._routine_plans
        async with runtime.writer_host.exclusive():
            await asyncio.wait_for(owner.run_once(), 5)
            assert owner._pending_writes
        await settle_writes(owner)
        assert not owner._pending_writes
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", ["reuse_decision", "new_decision"])
async def test_cycle_while_backlog_worker_is_blocked(tmp_path, monkeypatch, scenario):
    path = tmp_path / "pending-decision.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="pending-decision-install",
        change_set_fingerprint="pending-decision-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view
    calls = []

    class Services:
        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            calls.append((domain, service, data))

    owner = HAActiveCycle(
        SimpleNamespace(
            states=states,
            services=Services(),
            loop=asyncio.get_running_loop(),
            is_running=True,
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    entered, released = Event(), Event()
    original = QueueAttemptBatchWrite.__call__

    def held_batch(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    try:
        await owner.run_once()
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await owner._task
        with connect(path) as connection:
            committed_before = connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone()[0]
        owner.request_cycle = lambda: None
        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_batch)
        if scenario == "reuse_decision":
            states.get("light.lamp").state = "on"
            for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
                states.get(entity_id).state = "on"
                states.get(entity_id).last_reported = datetime.now(UTC)
        await asyncio.wait_for(owner.run_once(), 5)
        assert await asyncio.to_thread(entered.wait, 5)
        if scenario == "new_decision":
            for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
                states.get(entity_id).state = "on"
                states.get(entity_id).last_reported = datetime.now(UTC)
        await asyncio.wait_for(owner.run_once(), 5)
        assert bool(calls) is (scenario == "new_decision")
        assert len(owner._pending_writes) == 2
        batches = [entry[0] for entry in owner._pending_writes]
        phases = [
            any(
                record.prepared.fact.fact_type == "actuator.target_lifecycle"
                for record in batch._facts.values()
            )
            for batch in batches
        ]
        assert phases == ([True, False] if scenario == "reuse_decision" else [False, True])
        released.set()
        await owner._writer_task
        assert not owner._pending_writes
        with connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (committed_before + 2,)
    finally:
        released.set()
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_consented_entry_dispatches_before_failed_batch(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "heima.sqlite3")
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="routine-apply-install",
        change_set_fingerprint="routine-apply-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view
    order = []

    class Services:
        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            order.append("light")
            states.get("light.lamp").state = "on"

    hass = SimpleNamespace(
        states=states,
        services=Services(),
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        original = QueueAttemptBatchWrite.__call__

        def fail_before_commit(self, connection):
            order.append("batch")
            raise RuntimeError("before COMMIT")

        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_before_commit)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        assert order == ["light", "batch"]
        assert owner._pending_writes
        assert owner.retry_queue.queued_facts
        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", original)
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_consented_entry_calls_light_once_and_later_divergence_holds(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="routine-apply-install",
        change_set_fingerprint="routine-apply-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )
    authority_state = {"view": automatic}

    async def authority_view():
        return authority_state["view"]

    runtime.frozen_reaction_authority = authority_view

    class Services:
        def __init__(self):
            self.calls = []

        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            self.calls.append((domain, service, data))
            states.get("light.lamp").state = "on"

    services = Services()
    hass = SimpleNamespace(
        states=states,
        services=services,
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        if owner._task is not None:
            await drain(owner)
        assert services.calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
        assert not owner._apply.has_pending(("lamp", "on_off"))
        states.get("light.lamp").state = "off"
        await run_cycle(owner)
        assert len(owner.hold_admission_view().entries) == 1
        assert len(services.calls) == 1
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "off"
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
        await run_cycle(owner)
        assert len(services.calls) == 1
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        phases = [
            fact["value"]["phase"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.target_lifecycle"
        ]
        assert phases == ["decision", "complete_observation"]
        outcomes = [
            fact["value"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.apply_outcome"
        ]
        assert [(item["physical_outcome"], item["call_outcome"]) for item in outcomes] == [
            ("fully_confirmed", "completed")
        ]
        authority_state["view"] = freeze_reaction_authority(
            (
                (
                    ReactionIdentity(reaction_id, generation_id, True),
                    ReactionAuthorityState("disabled", False, True, "resident"),
                ),
            ),
            initial.layer5_generation_fingerprint,
        )
        await run_cycle(owner)
        assert owner.hold_admission_view().entries == ()
        assert len(services.calls) == 1
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        facts = [json.loads(data)["fact"] for (data,) in rows]
        assert [
            fact["value"]["event"] for fact in facts if fact["fact_type"] == "manual_hold.lifecycle"
        ][-1] == "invalidated"
        assert [
            fact["value"]["phase"]
            for fact in facts
            if fact["fact_type"] == "actuator.target_lifecycle"
        ][-1] == "closed"
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("consented", "light_state", "stale_authority", "expected_admission"),
    [
        (False, "off", False, "not_reached"),
        (True, "unavailable", False, "blocked"),
        (True, "off", True, "admitted"),
    ],
)
async def test_entry_fences_consent_observation_and_stale_authority(
    tmp_path, consented, light_state, stale_authority, expected_admission
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("light.lamp").state = light_state
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="blocked-install",
        change_set_fingerprint="blocked-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    authority = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, consented, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return authority

    runtime.frozen_reaction_authority = authority_view

    class Services:
        calls = 0

        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            self.calls += 1

    services = Services()
    hass = SimpleNamespace(
        states=states,
        services=services,
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        if stale_authority:
            live_power = owner._live_power

            def revoke_at_dispatch_fence(step):
                runtime._reaction_authority_revision += 1
                return live_power(step)

            owner._live_power = revoke_at_dispatch_fence
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        assert services.calls == 0
        with connect(path) as connection:
            values = [
                fact["value"]
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if (fact := json.loads(data)["fact"])["fact_type"].startswith("reaction.decision.")
            ]
        if stale_authority:
            assert [value for value in values if value["outcome"] == "eligible"][-1][
                "admission"
            ] == expected_admission
        else:
            assert values[-1]["admission"] == expected_admission
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_service_completion_without_physical_match_times_out_then_late_match_anchors(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(active_cycle_execution, "LIGHT_CONFIRMATION_WINDOW", Window(0.05))
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="timeout-install",
        change_set_fingerprint="timeout-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view

    class Services:
        calls = 0

        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            self.calls += 1

    services = Services()
    hass = SimpleNamespace(
        states=states,
        services=services,
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        await asyncio.sleep(0.08)
        if owner._task is not None:
            await drain(owner)
        assert services.calls == 1
        assert not owner._apply.has_pending(("lamp", "on_off"))
        assert owner.hold_admission_view().entries == ()
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        phases = [
            fact["value"]["phase"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.target_lifecycle"
        ]
        assert phases == ["decision"]
        outcomes = [
            fact["value"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.apply_outcome"
        ]
        assert [(item["physical_outcome"], item["reason"]) for item in outcomes] == [
            ("unconfirmed", "observation_timeout")
        ]
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        phases = [
            fact["value"]["phase"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.target_lifecycle"
        ]
        assert phases == ["decision", "complete_observation"]
        assert services.calls == 1
        with connect(path) as connection:
            outcomes = [
                json.loads(data)["fact"]["value"]
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if json.loads(data)["fact"]["fact_type"] == "actuator.apply_outcome"
            ]
        assert len(outcomes) == 1
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["construction", "admission"])
async def test_failed_hold_audit_keeps_cycle_and_blocks_continuity(tmp_path, monkeypatch, failure):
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
        operation_id="hold-audit-install",
        change_set_fingerprint="hold-audit-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True, data={})
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    hass.data["heima_active_cycle"] = owner
    try:
        assert owner.last_clock_comparison is None
        await run_cycle(owner)
        channel = owner._normalizer._channels[("lamp", "on_off")]
        owner.confirm_reaction_target(
            ConfirmedChannelTarget(
                "lamp",
                "on_off",
                "reaction-1",
                "reaction-generation-1",
                "activation-1",
                "target-1",
                (("power", "false"),),
                channel.epoch_id,
                channel.revision,
                Window(60),
            )
        )
        original = divergence_hold_event.build_house_fact
        original_check = EventClaimAdmission.check
        attempted_at = None

        def fail_hold(*args, **kwargs):
            nonlocal attempted_at
            if kwargs["fact_type"] == "manual_hold.lifecycle":
                attempted_at = kwargs["when"]
                if failure == "construction":
                    raise PayloadValidationError(PayloadErrorCode.SIZE)
            return original(*args, **kwargs)

        def refuse_hold(self, **kwargs):
            nonlocal attempted_at
            if kwargs["producer_id"] == "layer0.divergence_hold" and failure == "admission":
                attempted_at = kwargs["when"]
                self._diagnostics.record(
                    producer_id=kwargs["producer_id"],
                    code="event_claim_violation",
                    offending_ref="hold-claim",
                    when=kwargs["when"],
                )
                return False
            return original_check(self, **kwargs)

        monkeypatch.setattr(divergence_hold_event, "build_house_fact", fail_hold)
        monkeypatch.setattr(EventClaimAdmission, "check", refuse_hold)
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        assert not owner._blocked
        hold = owner.divergence_holds[0]
        assert hold.entry in owner._holds.view().entries
        assert _divergence_holds(hass)["entries"][0]["audit_constructed"] is False
        assert not any(
            item.fact.fact_type == "manual_hold.lifecycle"
            for item in owner.retry_queue.queued_facts
        )
        with connect(path) as connection:
            assert not any(
                json.loads(data)["fact"]["fact_type"] == "manual_hold.lifecycle"
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            )
        diagnostic = owner.producer_diagnostics
        assert len(diagnostic) == 1
        assert (diagnostic[0].code, diagnostic[0].offending_ref) == (
            ("hold_audit_construction_failed", hold.entry.hold_id)
            if failure == "construction"
            else ("event_claim_violation", "hold-claim")
        )
        assert attempted_at is not None
        assert owner._read_producer_accounting(None).producer_blocked_at == attempted_at
        stream = EventBufferStream(
            "manual_hold.lifecycle",
            owner._preview.registry.actuators.by_id["lamp"].where,
        )
        continuity = owner._continuity.snapshot(owner._last_complete_intake.barrier, (stream,))
        assert len(continuity.stream_gaps[stream]) == 1
        assert continuity.stream_gaps[stream][0].reason == "required_stream_unavailable"
        assert continuity.stream_gaps[stream][0].interval.start == attempted_at
        assert continuity.stream_metadata_trustworthy[stream] is False
        await run_cycle(owner)
        assert not owner._blocked
    finally:
        await owner.aclose()
        await runtime.aclose()


def test_active_cycle_records_last_clock_comparison():
    observed = []
    owner = SimpleNamespace(_gaps=SimpleNamespace(observe=observed.append))
    comparison = ClockComparison("2026-01-01T00:00:00.000000+00:00", 0, None)
    HAActiveCycle._observe_clock(owner, comparison)
    assert owner._last_clock_comparison is comparison
    assert observed == [comparison]


@given(st.integers(min_value=-60, max_value=60))
@settings(suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_repeated_hold_audit_failure_opens_one_gap_per_stream(monkeypatch, other_offset):
    room_a = EventBufferStream("manual_hold.lifecycle", Location("room", room_id="a"))
    room_b = EventBufferStream("manual_hold.lifecycle", Location("room", room_id="b"))
    continuity = InProcessContinuity((room_a, room_b), generation_id="generation")
    owner = SimpleNamespace(
        _preview=SimpleNamespace(
            registry=SimpleNamespace(
                actuators=SimpleNamespace(
                    by_id={
                        "a": SimpleNamespace(where=room_a.where),
                        "b": SimpleNamespace(where=room_b.where),
                    }
                )
            )
        ),
        _coordinator=None,
        _event_claims=None,
        _event_buffer=None,
        _continuity=continuity,
        _event_diagnostics=None,
        _actuator_generation_fingerprint="fingerprint",
        _hold_audit_blocked_at=None,
        _hold_audit_failures={},
        _hold_audit_discards={},
        _hold_audit_gap_streams=set(),
    )
    batch = SimpleNamespace(bind_event_ingress=lambda **kwargs: SimpleNamespace())
    lease = SimpleNamespace(
        state=SimpleNamespace(correlation_id="cycle"),
        tick=SimpleNamespace(when="2026-01-01T00:00:00.000000+00:00"),
    )
    monkeypatch.setattr(
        active_cycle_execution, "emit_hold_transition", lambda *args, **kwargs: False
    )
    _, emit_hold, _ = active_cycle_execution.ActiveCycleExecutionOwner._bind_cycle_events(
        owner, lease, batch
    )
    first = SimpleNamespace(
        observed_at="2026-01-01T00:00:01.000000+00:00",
        operation_id="one",
        entry=SimpleNamespace(key=("a", "on_off")),
        target=SimpleNamespace(actuator_id="a"),
    )
    second = SimpleNamespace(
        observed_at="2026-01-01T00:00:02.000000+00:00",
        operation_id="two",
        entry=SimpleNamespace(key=("a", "on_off")),
        target=SimpleNamespace(actuator_id="a"),
    )
    other = SimpleNamespace(
        observed_at=format_instant(
            datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=other_offset)
        ),
        operation_id="three",
        entry=SimpleNamespace(key=("b", "on_off")),
        target=SimpleNamespace(actuator_id="b"),
    )
    emit_hold(first)
    owner._hold_audit_discards[first.entry.key] = first.operation_id
    emit_hold(second)
    assert owner._hold_audit_discards == {}
    assert owner._hold_audit_blocked_at == first.observed_at
    assert owner._hold_audit_failures == {first.entry.key: second.operation_id}
    assert len(continuity._boundaries) == 1
    emit_hold(other)
    assert len(continuity._boundaries) == 2
    assert owner._hold_audit_blocked_at == min(first.observed_at, other.observed_at)
    assert owner._hold_audit_failures[first.entry.key] == second.operation_id
    assert owner._hold_audit_failures[other.entry.key] == other.operation_id


@pytest.mark.asyncio
async def test_hold_diagnostics_follow_queued_lifecycle_acknowledgement(tmp_path, monkeypatch):
    runtime = await start_ha_runtime(tmp_path / "heima.sqlite3")
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    preview = stage_change_set_preview(
        stage_first_start_change_set(make_change_set(), area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="hold-diagnostics-install",
        change_set_fingerprint="hold-diagnostics-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True, data={})
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    hass.data["heima_active_cycle"] = owner
    try:
        await run_cycle(owner)
        channel = owner._normalizer._channels[("lamp", "on_off")]
        owner.confirm_reaction_target(
            ConfirmedChannelTarget(
                "lamp",
                "on_off",
                "reaction-1",
                "reaction-generation-1",
                "activation-1",
                "target-1",
                (("power", "false"),),
                channel.epoch_id,
                channel.revision,
                Window(60),
            )
        )
        original = QueueAttemptBatchWrite.__call__
        failed = False

        def fail_hold_once(self, connection):
            nonlocal failed
            if (
                not failed
                and self.attempt.lease is not None
                and any(
                    item.fact.fact_type == "manual_hold.lifecycle"
                    for item in self.attempt.lease.items
                )
            ):
                failed = True
                raise RuntimeError("before COMMIT")
            return original(self, connection)

        monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_hold_once)
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        assert failed
        queued = [
            item.fact
            for item in owner.retry_queue.queued_facts
            if item.fact.fact_type == "manual_hold.lifecycle"
        ]
        assert len(queued) == 1
        hold = _divergence_holds(hass)["entries"][0]
        assert hold["durability_pending"] is True
        assert hold["audit_discarded"] is False
        assert hold["written"] is False
        assert hold["last_operation_id"] == queued[0].value["operation_id"]
        assert hold["expected_fingerprint"] == queued[0].value["expected_fingerprint"]
        assert hold["observed_fingerprint"] == queued[0].value["observed_fingerprint"]
        assert hold["expected_fingerprint"] == facet_fingerprint(hold["expected_values"])
        await run_cycle(owner)
        written = _divergence_holds(hass)["entries"][0]
        assert written["durability_pending"] is False
        assert written["audit_discarded"] is False
        assert written["written"] is True
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_confirmed_light_divergence_holds_then_expires_without_manual_claim(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    change_set = make_change_set()
    actuator_edit = next(item for item in change_set["edits"] if item["object_kind"] == "actuator")
    actuator_edit["payload"]["hold_duration"] = {"seconds": 0.05}
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="hold-install",
        change_set_fingerprint="hold-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(owner)
        channel = owner._normalizer._channels[("lamp", "on_off")]
        owner.confirm_reaction_target(
            ConfirmedChannelTarget(
                "lamp",
                "on_off",
                "reaction-1",
                "reaction-generation-1",
                "activation-1",
                "target-1",
                (("power", "false"),),
                channel.epoch_id,
                channel.revision,
                Window(0.05),
            )
        )
        states.get("light.lamp").state = "on"
        await run_cycle(owner)
        assert len(owner.hold_admission_view().entries) == 1
        await asyncio.sleep(0.08)
        if owner._task is not None:
            await drain(owner)
        assert owner.hold_admission_view().entries == ()
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        events = [
            fact
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"] == "manual_hold.lifecycle"
        ]
        assert [event["value"]["event"] for event in events] == ["activated", "expired"]
        assert events[0]["value"]["origin"] == "unknown"
        assert events[0]["value"]["origin_evidence"] == "none"
        assert not any(
            json.loads(data)["fact"]["fact_type"] == "actuator.manual_control" for (data,) in rows
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_vacancy_restart_requalifies_with_full_location_sql_fact(tmp_path):
    path = tmp_path / "vacancy-restart.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(maximum=60)
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_change_set_preview(
        registry,
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="vacancy-restart-install",
        change_set_fingerprint="vacancy-restart-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    first = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(first)
        await asyncio.sleep(0.12)
        if first._task is not None:
            await drain(first)
        assert first._routine_delay._occurrences
        first_action = next(iter(first._routine_delay._occurrences.values())).action_id
    finally:
        await first.aclose()
    with connect(path) as connection:
        room_facts = [
            fact
            for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            if (fact := json.loads(data)["fact"])["fact_type"] == "occupancy"
            and fact["where"]["scope"] == "room"
        ]
        assert room_facts
        assert room_facts[-1]["where"] != {"scope": "room", "room_id": "living"}
        before = sum(
            json.loads(data)["fact"]["fact_type"] == "occupancy"
            for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
        )
    second = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(second)
        await asyncio.sleep(0.12)
        if second._task is not None:
            await drain(second)
        assert second._routine_delay._occurrences
        assert next(iter(second._routine_delay._occurrences.values())).action_id != first_action
        with connect(path) as connection:
            after = sum(
                json.loads(data)["fact"]["fact_type"] == "occupancy"
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
            )
        assert after > before
        states.get("binary_sensor.motion").state = "unavailable"
        states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
        await run_cycle(second)
        await asyncio.sleep(0.12)
        if second._task is not None:
            await drain(second)
        assert next(iter(second._routine_delay._occurrences.values())).suspended
    finally:
        await second.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_authority_retires_armed_vacancy_delay_on_next_cycle(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "vacancy-revoke.sqlite3")
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(maximum=60)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="vacancy-revoke-install",
        change_set_fingerprint="vacancy-revoke-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )
    authority_state = {"view": automatic}

    async def authority_view():
        return authority_state["view"]

    runtime.frozen_reaction_authority = authority_view
    owner = HAActiveCycle(
        SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        assert owner._routine_delay._occurrences
        assert any(job.owner == "layer5.delayed_action" for job in owner._scheduler.pending_jobs)
        authority_state["view"] = initial
        await run_cycle(owner)
        assert owner._routine_delay._occurrences == {}
        assert not any(
            job.owner == "layer5.delayed_action" for job in owner._scheduler.pending_jobs
        )
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_authority_retires_pending_apply_and_ignores_late_deadline(tmp_path, monkeypatch):
    monkeypatch.setattr(active_cycle_execution, "LIGHT_CONFIRMATION_WINDOW", Window(10))
    path = tmp_path / "apply-revoke.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="apply-revoke-install",
        change_set_fingerprint="apply-revoke-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )
    authority_state = {"view": automatic}

    async def authority_view():
        return authority_state["view"]

    runtime.frozen_reaction_authority = authority_view

    class Services:
        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            return None

    owner = HAActiveCycle(
        SimpleNamespace(
            states=states,
            services=Services(),
            loop=asyncio.get_running_loop(),
            is_running=True,
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        pending = owner._apply.pending_steps()
        assert len(pending) == 1
        job = owner._scheduler._pending[("layer5.pending_apply", pending[0].apply_step_id)]
        authority_state["view"] = initial
        await run_cycle(owner)
        assert owner._apply.pending_steps() == ()
        assert not any(
            item.owner == "layer5.pending_apply" for item in owner._scheduler.pending_jobs
        )
        job.callback(job.job)
        await run_cycle(owner)
        with connect(path) as connection:
            outcomes = [
                fact["value"]
                for (data,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if (fact := json.loads(data)["fact"])["fact_type"] == "actuator.apply_outcome"
            ]
        assert [(item["physical_outcome"], item["reason"]) for item in outcomes] == [
            ("unconfirmed", "authority_revoked")
        ]
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
async def test_restart_drops_live_hold_and_first_light_observation_is_only_baseline(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    states.get("binary_sensor.motion").last_reported = datetime.now(UTC)
    change_set = make_change_set()
    actuator = next(item for item in change_set["edits"] if item["object_kind"] == "actuator")
    actuator["payload"]["hold_duration"] = {"seconds": 30}
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="restart-hold-install",
        change_set_fingerprint="restart-hold-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    hass = SimpleNamespace(states=states, loop=asyncio.get_running_loop(), is_running=True)
    first = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(first)
        observed = first._normalizer.snapshot("lamp", "on_off")
        assert observed is not None
        first.confirm_reaction_target(
            ConfirmedChannelTarget(
                "lamp",
                "on_off",
                "routine",
                "gen",
                "activation",
                "target",
                (("power", "false"),),
                observed.epoch_id,
                observed.revision,
                Window(30),
            )
        )
        states.get("light.lamp").state = "on"
        await run_cycle(first)
        assert len(first.hold_admission_view().entries) == 1
    finally:
        await first.aclose()
    second = HAActiveCycle(hass, runtime, runtime.active_composition, control=NoBusControlIngress())
    try:
        await run_cycle(second)
        assert second.hold_admission_view().entries == ()
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        hold_events = [
            json.loads(data)["fact"]["value"]["event"]
            for (data,) in rows
            if json.loads(data)["fact"]["fact_type"] == "manual_hold.lifecycle"
        ]
        assert hold_events == ["activated"]
    finally:
        await second.aclose()
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("edge_context", "observed"),
    [("heima", True), ("fresh", True), ("heima", False)],
)
async def test_heima_confirmation_is_heima_origin_and_self_check_failure_is_diagnosed(
    tmp_path, edge_context, observed
):
    """Layer 0 §5.1.1 rule 1 (Heima context or pending match); CA4-173 diagnostic."""
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    states = sample_states()
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = routine_change_set(power=True)
    preview = stage_change_set_preview(
        stage_first_start_change_set(change_set, area_names={}, states=states),
        layer5_edits=decode_change_set(change_set).layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="origin-install",
        change_set_fingerprint="origin-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    initial = await runtime.frozen_reaction_authority()
    reaction_id, generation_id, _ = initial.active_modes[0]
    automatic = freeze_reaction_authority(
        (
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            ),
        ),
        initial.layer5_generation_fingerprint,
    )

    async def authority_view():
        return automatic

    runtime.frozen_reaction_authority = authority_view
    ids = iter(range(100))
    control = HAControlContextIngress(
        asyncio.get_running_loop(), lambda: SimpleNamespace(id=f"ctx-{next(ids)}")
    )

    class Services:
        async def async_call(self, domain, service, data, *, blocking, return_response, context):
            if observed:
                control.on_call_service(call_service_event(context))
            lamp = states.get("light.lamp")
            lamp.state = "on"
            lamp.context = context if edge_context == "heima" else SimpleNamespace(id="device")

    hass = SimpleNamespace(
        states=states,
        services=Services(),
        loop=asyncio.get_running_loop(),
        is_running=True,
    )
    owner = HAActiveCycle(hass, runtime, runtime.active_composition, control=control)
    try:
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await run_cycle(owner)
        if owner._task is not None:
            await drain(owner)
        assert not owner._apply.has_pending(("lamp", "on_off"))
        with connect(path) as connection:
            rows = connection.execute(
                "SELECT fact_bytes FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
            ).fetchall()
        changed = [
            fact["value"]
            for (data,) in rows
            if (fact := json.loads(data)["fact"])["fact_type"].startswith("actuator.channel_state.")
            and fact["value"]["changed_facets"]
        ]
        assert [(item["origin"], item["control_edge_id"]) for item in changed] == [("heima", None)]
        diagnostics = owner._event_diagnostics.snapshot()
        key = ("layer0.manual_control_ingress", "call_service_not_observed")
        assert (key in diagnostics) is not observed
        assert control.enabled is observed
        replacement = HAActiveCycle(hass, runtime, runtime.active_composition, control=control)
        try:
            assert (key in replacement._event_diagnostics.snapshot()) is not observed
            assert replacement._control.enabled is observed
            if not observed:
                assert replacement._event_diagnostics.snapshot()[key] == diagnostics[key]
        finally:
            await replacement.aclose()
    finally:
        await owner.aclose()
        await runtime.aclose()
