"""Frozen room-entry decisions require a coherent transition and casa guard."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import LearnedWindow, Window
from custom_components.heima.v3.runtime.routine_decision import (
    RoutineMember,
    RoutinePlan,
    StateTransitionInput,
    evaluate_routine,
)

ROOM = Location("room", room_id="lab")
CASA = Location("casa")
PLAN = RoutinePlan(
    "routine",
    "routine.actuation_bundle",
    "1",
    ROOM,
    "absent",
    "present",
    CASA,
    (RoutineMember("lamp", "on_off", True),),
    "plan-fingerprint",
)
DELAYED_PLAN = RoutinePlan(
    "routine",
    "routine.actuation_bundle",
    "1",
    ROOM,
    "present",
    "absent",
    CASA,
    (RoutineMember("lamp", "on_off", False),),
    "delay-fingerprint",
    LearnedWindow(Window(60), "occupancy", ROOM, Window(60), Window(3600)),
    "light_state.power_off.room_vacancy_return_delay.v1",
)


@pytest.mark.parametrize(
    ("current", "available", "guard", "ready", "outcome"),
    [
        ("absent", True, "present", True, "eligible"),
        ("absent", True, "present", False, "not_triggered"),
        ("present", True, "present", True, "not_triggered"),
        ("absent", False, "present", True, "abstained"),
        ("absent", True, "absent", True, "guards_unsatisfied"),
        ("absent", True, None, True, "abstained"),
    ],
)
def test_delayed_vacancy_requires_due_current_absence_and_casa_guard(
    current, available, guard, ready, outcome
):
    claims = {DELAYED_PLAN.trigger_key: fact(current, available=available)}
    if guard is not None:
        claims[DELAYED_PLAN.guard_key] = fact(guard)
    frozen = SimpleNamespace(
        snapshot_id="snapshot",
        reaction_authority_view=SimpleNamespace(
            active_modes=(("routine", "generation", "automatic"),)
        ),
        semantic_claims=claims,
        state_transition_inputs=(),
    )
    assert evaluate_routine(DELAYED_PLAN, frozen, delayed_ready=ready).outcome == outcome
    if not ready:
        assert evaluate_routine(DELAYED_PLAN, frozen).outcome == outcome


@pytest.mark.spec("CA4-195/S1")
@pytest.mark.spec("CA4-195/S2")
@pytest.mark.spec("CA4-195/S3")
@pytest.mark.spec("CA4-195/S4")
@pytest.mark.parametrize(
    ("room", "available", "ready", "outcome"),
    [
        ("absent", True, True, "eligible"),
        ("present", True, True, "not_triggered"),
        ("absent", False, True, "abstained"),
        ("absent", True, False, "not_triggered"),
    ],
)
def test_guardless_vacancy_keeps_room_due_decision(room, available, ready, outcome):
    plan = replace(DELAYED_PLAN, guard_where=None)
    claims = {
        plan.trigger_key: fact(room, available=available),
        state_identity_key("occupancy", CASA): fact("absent", available=False),
    }
    frozen = SimpleNamespace(
        snapshot_id="snapshot",
        reaction_authority_view=SimpleNamespace(
            active_modes=(("routine", "generation", "automatic"),)
        ),
        semantic_claims=claims,
        state_transition_inputs=(),
    )
    assert plan.guard_key is None
    assert evaluate_routine(plan, frozen, delayed_ready=ready).outcome == outcome


def fact(value, *, available=True, configuration="same", route="route"):
    return SimpleNamespace(
        value=value,
        how=SimpleNamespace(
            available=available,
            source=SimpleNamespace(
                configuration_fingerprint=configuration,
                route_fingerprint=route,
            ),
        ),
    )


def snapshot(previous, current, guard, *, authority=True):
    return SimpleNamespace(
        snapshot_id="frozen-snapshot",
        reaction_authority_view=SimpleNamespace(
            active_modes=(("routine", "configuration-generation", "automatic"),)
            if authority
            else (),
        ),
        state_transition_inputs=(StateTransitionInput(PLAN.trigger_key, previous, current),),
        semantic_claims={} if guard is None else {PLAN.guard_key: guard},
    )


@pytest.mark.spec("CA4-202/S8")
@pytest.mark.spec("CA4-202/S12")
@pytest.mark.parametrize(
    ("current", "available", "guard", "outcome", "triggered"),
    [
        ("present", True, "present", "eligible", True),
        ("present", True, "absent", "guards_unsatisfied", True),
        ("present", True, None, "abstained", True),
        ("present", False, "present", "abstained", False),
        ("absent", True, "present", "not_triggered", False),
    ],
)
def test_continuation_uses_current_value_without_transition_pair(
    current, available, guard, outcome, triggered
):
    frozen = snapshot(None, fact("absent"), fact(guard) if guard is not None else None)
    frozen.semantic_claims[PLAN.trigger_key] = fact(current, available=available)
    result = evaluate_routine(PLAN, frozen, continuation=True)
    assert (result.outcome, result.triggered) == (outcome, triggered)


@pytest.mark.parametrize(
    ("previous", "current", "guard", "outcome", "reasons", "suppressions", "failed"),
    [
        (fact("absent"), fact("present"), fact("present"), "eligible", (), (), ()),
        (None, fact("present"), fact("present"), "abstained", (), ("missing_required_input",), ()),
        (
            fact("absent", available=False),
            fact("present"),
            fact("present"),
            "abstained",
            (),
            ("missing_required_input",),
            (),
        ),
        (
            fact("absent"),
            fact("present", available=False),
            fact("present"),
            "abstained",
            (),
            ("missing_required_input",),
            (),
        ),
        (
            fact("absent", configuration="old"),
            fact("present"),
            fact("present"),
            "abstained",
            (),
            ("missing_required_input",),
            (),
        ),
        (
            fact("absent", route="old"),
            fact("present"),
            fact("present"),
            "abstained",
            (),
            ("missing_required_input",),
            (),
        ),
        (
            fact("present"),
            fact("present"),
            fact("present"),
            "not_triggered",
            ("trigger_not_matched",),
            (),
            (),
        ),
        (fact("absent"), fact("present"), None, "abstained", (), ("missing_required_input",), ()),
        (
            fact("absent"),
            fact("present"),
            fact("present", available=False),
            "abstained",
            (),
            ("missing_required_input",),
            (),
        ),
        (
            fact("absent"),
            fact("present"),
            fact("absent"),
            "guards_unsatisfied",
            ("semantic_guard_unsatisfied",),
            (),
            ("occupancy",),
        ),
    ],
)
def test_frozen_routine_decision_table(
    previous, current, guard, outcome, reasons, suppressions, failed
):
    result = evaluate_routine(PLAN, snapshot(previous, current, guard))
    assert result.plan is PLAN
    assert result.configuration_generation_id == "configuration-generation"
    assert result.mode == "automatic"
    assert result.snapshot_id == "frozen-snapshot"
    assert (
        result.outcome,
        result.evaluation_reason_codes,
        result.suppression_reason_codes,
        result.failed_guard_capabilities,
    ) == (
        outcome,
        reasons,
        suppressions,
        failed,
    )


def test_missing_authority_projection_rejects_instead_of_inventing_a_mode():
    with pytest.raises(ValueError, match="^Configured Reaction has no authority projection$"):
        evaluate_routine(
            PLAN, snapshot(fact("absent"), fact("present"), fact("present"), authority=False)
        )


def test_missing_declared_transition_abstains():
    frozen = snapshot(fact("absent"), fact("present"), fact("present"))
    frozen.state_transition_inputs = ()
    result = evaluate_routine(PLAN, frozen)
    assert result.outcome == "abstained"
    assert result.suppression_reason_codes == ("missing_required_input",)
