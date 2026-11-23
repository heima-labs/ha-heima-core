"""Process-local lifecycle of guard-vetoed state-transition activations."""

from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.active_cycle_execution import (
    ActiveCycleExecutionOwner,
    _keeps_continuation_open,
)
from custom_components.heima.v3.runtime.routine_continuation import RoutineContinuationOwner
from custom_components.heima.v3.runtime.routine_decision import (
    RoutineEvaluation,
    RoutineMember,
    RoutinePlan,
)

ROOM = Location("room", room_id="lab")
PLAN = RoutinePlan(
    "routine",
    "routine.actuation_bundle",
    "1",
    ROOM,
    "absent",
    "present",
    Location("casa"),
    (RoutineMember("lamp", "on_off", True),),
    "fingerprint",
)


@pytest.mark.spec("CA4-202/S9")
@pytest.mark.spec("CA4-202/S10")
def test_authority_and_restart_forget_open_activation():
    owner = RoutineContinuationOwner()
    owner.open("routine", "generation", "activation", (False, True))
    assert owner.get("routine", "generation").activation_id == "activation"
    assert owner.get("routine", "generation").signature == (False, True)
    owner.retain_automatic(frozenset({("routine", "generation")}))
    assert owner.get("routine", "generation") is not None
    owner.retain_automatic(frozenset({("routine", "successor")}))
    assert owner.get("routine", "generation") is None
    assert RoutineContinuationOwner().get("routine", "generation") is None


@pytest.mark.spec("CA4-202/S8")
@pytest.mark.spec("CA4-202/S9")
def test_signature_update_keeps_id_and_retire_reactions_clears_all_generations():
    owner = RoutineContinuationOwner()
    owner.open("routine", "old", "activation", (False, True))
    owner.open("routine", "new", "successor", (False, True))
    owner.update_signature("routine", "old", (True, True))
    assert owner.get("routine", "old").activation_id == "activation"
    assert owner.get("routine", "old").signature == (True, True)
    owner.retire_reactions(frozenset({"routine"}))
    assert owner.get("routine", "old") is None
    assert owner.get("routine", "new") is None


@pytest.mark.spec("CA4-202/S5")
@pytest.mark.spec("CA4-202/S16")
@pytest.mark.spec("CA4-202/S17")
def test_member_channel_retirement_is_exact():
    owner = RoutineContinuationOwner()
    owner.open("routine", "generation", "activation", ())
    owner.retire_channel(("other", "on_off"), (PLAN,))
    assert owner.get("routine", "generation") is not None
    owner.retire_channel(("lamp", "on_off"), (PLAN,))
    assert owner.get("routine", "generation") is None


@given(st.text(min_size=1))
def test_unrelated_channels_never_retire_member_activation(actuator_id):
    owner = RoutineContinuationOwner()
    owner.open("routine", "generation", "activation", ())
    owner.retire_channel((actuator_id, "other"), (PLAN,))
    assert owner.get("routine", "generation") is not None
    owner.retire_channel(("lamp", "on_off"), (PLAN,))
    assert owner.get("routine", "generation") is None


@pytest.mark.spec("CA4-202/S5")
@pytest.mark.spec("CA4-202/S17")
@pytest.mark.parametrize(
    ("origin", "retained"),
    [("heima", True), ("external_automation", False), ("manual", False)],
)
def test_only_non_heima_member_edge_retires_open_activation(origin, retained):
    continuation = RoutineContinuationOwner()
    continuation.open("routine", "generation", "activation", ())
    owner = SimpleNamespace(
        _routine_continuation=continuation,
        _routine_plans=(PLAN,),
        _apply=SimpleNamespace(observe=lambda edge: (False, None, None)),
        _holds=SimpleNamespace(observe=lambda edge, manual_actor: None),
    )
    ctx = SimpleNamespace(due_holds={}, due_applies={})
    edge = SimpleNamespace(
        actuator_id="lamp",
        controlled_channel="on_off",
        origin=origin,
        origin_proof="approved_physical_control",
    )
    ActiveCycleExecutionOwner._on_changed_edge(owner, ctx, edge, None)
    assert (continuation.get("routine", "generation") is not None) is retained


@pytest.mark.spec("CA4-202/S11")
@pytest.mark.spec("CA4-202/S12")
@pytest.mark.spec("CA4-202/S15")
@pytest.mark.parametrize(
    ("triggered", "mode", "outcome", "suppressions", "admission", "codes", "expected"),
    [
        (True, "automatic", "guards_unsatisfied", (), "not_reached", set(), True),
        (True, "automatic", "abstained", ("missing_required_input",), "not_reached", set(), True),
        (True, "automatic", "eligible", (), "blocked", {"action_guard_active"}, True),
        (False, "automatic", "guards_unsatisfied", (), "not_reached", set(), False),
        (True, "notification_only", "guards_unsatisfied", (), "not_reached", set(), False),
        (True, "automatic", "abstained", (), "not_reached", set(), False),
        (True, "automatic", "eligible", (), "admitted", set(), False),
        (True, "automatic", "eligible", (), "blocked", {"manual_hold_active"}, False),
        (
            True,
            "automatic",
            "eligible",
            (),
            "blocked",
            {"action_guard_active", "manual_hold_active"},
            False,
        ),
    ],
)
def test_only_guard_veto_or_missing_input_keeps_activation(
    triggered, mode, outcome, suppressions, admission, codes, expected
):
    evaluation = RoutineEvaluation(
        PLAN,
        "generation",
        mode,
        "snapshot",
        outcome,
        (),
        suppressions,
        (),
        triggered,
    )
    assert _keeps_continuation_open(evaluation, admission, codes) is expected
