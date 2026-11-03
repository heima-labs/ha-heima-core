"""Layer 0 §5.1.1 ordered origin proof and temporal boundaries."""

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    VerifiedObservationOrigin,
)
from custom_components.heima.v3.runtime.manual_origin_classifier import (
    CallFact,
    EdgeContext,
    OriginDecision,
    classify_manual_origin,
)

_ACTOR = UserActor("resident", False)
_CALL = CallFact(
    1,
    "dashboard",
    100.0,
    "light",
    "turn_on",
    frozenset({"light.lamp"}),
    False,
    True,
    "user",
    _ACTOR,
    {"light.lamp": "on"},
)
_CONTEXT = EdgeContext(False, "no_user", None)


def _decide(
    *,
    call=_CALL,
    context=_CONTEXT,
    pending=(),
    power="on",
    at=108.0,
    heima=False,
    enabled=True,
):
    return classify_manual_origin(
        heima=heima,
        ingress_enabled=enabled,
        entity_id="light.lamp",
        new_power=power,
        edge_at=at,
        context=context,
        pending=pending,
    )


def test_heima_exclusion_precedes_every_other_rule():
    result = _decide(
        heima=True,
        context=replace(_CONTEXT, first_call=_CALL),
        pending=(_CALL,),
    )
    assert (result.origin.origin, result.consumed_call_id) == ("heima", None)


@pytest.mark.parametrize(
    "at,expected",
    [(100.0, "manual"), (160.0, "manual"), (160.001, "external_automation")],
)
def test_context_direct_proof_uses_sixty_second_inclusive_window(at, expected):
    context = EdgeContext(False, "user", _CALL)
    result = _decide(context=context, at=at)
    assert result.origin.origin == expected
    assert result.user_actor == (_ACTOR if expected == "manual" else None)


@pytest.mark.parametrize(
    "change",
    [
        {"first_of_context": False},
        {"has_parent": True},
        {"actor_class": "system_user", "user_actor": None},
        {"domain": "script"},
        {"service": "reload"},
        {"explicit_targets": frozenset()},
        {"consumed_entities": frozenset({"light.lamp"})},
    ],
)
def test_direct_proof_rejects_each_missing_condition(change):
    call = replace(_CALL, **change)
    result = _decide(context=EdgeContext(call.has_parent, call.actor_class, call))
    assert result.origin.origin == "external_automation"


def test_late_confirmation_oldest_consistent_call_wins_and_is_consumed():
    later = replace(
        _CALL,
        call_id=2,
        context_id="automation",
        fired_at=105.0,
        actor_class="no_user",
        user_actor=None,
        expected_powers={"light.lamp": "off"},
    )
    result = _decide(pending=(_CALL, later), at=108.0)
    assert (result.origin.origin, result.consumed_call_id) == ("manual", 1)
    result = _decide(pending=(later,), power="off", at=110.0)
    assert (result.origin.origin, result.consumed_call_id) == (
        "external_integration",
        2,
    )


def test_userless_call_with_a_parent_is_an_automation_without_one_an_integration():
    """D-I5-5: an HA automation run has a parent context and no user."""
    automation = replace(_CALL, actor_class="no_user", user_actor=None, has_parent=True)
    integration = replace(automation, has_parent=False)
    for call, origin, proof in (
        (automation, "external_automation", "automation_execution"),
        (integration, "external_integration", "integration_link"),
    ):
        for result in (
            _decide(context=EdgeContext(call.has_parent, "no_user", call)),
            _decide(pending=(call,)),
        ):
            assert (result.origin.origin, result.origin.proof) == (origin, proof)
            assert result.consumed_call_id == 1


def test_homeassistant_domain_can_prove_a_direct_command():
    call = replace(_CALL, domain="homeassistant")
    result = _decide(pending=(call,))
    assert result.origin.origin == "manual"
    assert result.consumed_call_id == 1


def test_user_root_automation_call_is_consumed_for_its_entity():
    call = replace(_CALL, first_of_context=False)
    result = _decide(pending=(call,))
    assert result.origin.origin == "external_automation"
    assert result.consumed_call_id == 1


def test_late_heima_call_keeps_heima_origin_without_manual_actor():
    call = replace(
        _CALL,
        heima=True,
        actor_class="no_user",
        user_actor=None,
        first_of_context=False,
    )
    result = _decide(pending=(call,), at=130.0)
    assert (
        result.origin.origin,
        result.origin.proof,
        result.user_actor,
        result.consumed_call_id,
    ) == ("heima", "none", None, 1)
    assert _decide(pending=(call,), at=130.0, enabled=False).origin.origin == "unknown"


def test_ambiguous_or_opposite_pending_call_blocks_physical_rule():
    assert (
        _decide(pending=(replace(_CALL, expected_powers={"light.lamp": None}),)).origin.origin
        == "unknown"
    )
    assert _decide(pending=(_CALL,), power="off").origin.origin == "unknown"


@pytest.mark.parametrize("at,origin", [(220.0, "external_automation"), (220.001, "unknown")])
def test_late_window_is_inclusive_and_pending_call_blocks_physical(at, origin):
    assert _decide(pending=(_CALL,), at=at).origin.origin == origin


def test_parent_rule_precedes_physical_and_self_check_only_disables_rules_two_three_five():
    parent = replace(_CONTEXT, has_parent=True)
    assert _decide(context=parent).origin.origin == "external_automation"
    assert _decide(context=parent, enabled=False).origin.origin == "external_automation"
    assert _decide(enabled=False).origin.origin == "unknown"
    physical = _decide()
    assert (physical.origin.origin, physical.origin.proof) == (
        "manual",
        "approved_physical_control",
    )
    assert _decide(context=replace(_CONTEXT, actor_class="user")).origin.origin == "unknown"
    assert _decide(pending=(_CALL,), enabled=False).origin.origin == "unknown"
    assert (
        _decide(
            context=EdgeContext(False, "user", _CALL),
            enabled=False,
        ).origin.origin
        == "unknown"
    )


@given(st.floats(min_value=0.0, max_value=59.999, allow_nan=False, allow_infinity=False))
def test_direct_proof_is_stable_inside_window(elapsed):
    result = _decide(pending=(_CALL,), at=100.0 + elapsed)
    assert result.origin.origin == "manual"
    assert result.user_actor == _ACTOR


@pytest.mark.parametrize("where", ["context", "pending"])
def test_call_fired_after_the_edge_never_explains_it(where):
    """time_fired after last_changed: elapsed < 0 is outside both windows."""
    context = EdgeContext(False, "user", _CALL) if where == "context" else _CONTEXT
    pending = (_CALL,) if where == "pending" else ()
    result = _decide(context=context, pending=pending, at=99.999)
    assert result.origin.origin != "manual"
    assert result.user_actor is None


_CALLS = st.builds(
    lambda call_id, fired_at, heima, direct, actor, power: replace(
        _CALL,
        call_id=call_id,
        fired_at=fired_at,
        heima=heima,
        first_of_context=direct,
        actor_class=actor,
        user_actor=_ACTOR if actor == "user" else None,
        expected_powers={"light.lamp": power},
    ),
    st.integers(1, 9),
    st.floats(0.0, 300.0, allow_nan=False),
    st.booleans(),
    st.booleans(),
    st.sampled_from(("no_user", "system_user", "user")),
    st.sampled_from(("on", "off", None)),
)


@given(
    heima=st.booleans(),
    enabled=st.booleans(),
    has_parent=st.booleans(),
    actor=st.sampled_from(("no_user", "system_user", "user")),
    first=st.none() | _CALLS,
    pending=st.lists(_CALLS, max_size=3).map(tuple),
    power=st.sampled_from(("on", "off")),
    at=st.floats(0.0, 300.0, allow_nan=False),
)
def test_origin_invariants_hold_for_any_evidence(
    heima, enabled, has_parent, actor, first, pending, power, at
):
    context = EdgeContext(has_parent, actor, first)
    result = _decide(
        heima=heima, enabled=enabled, context=context, pending=pending, power=power, at=at
    )
    if heima:
        assert result == OriginDecision(VerifiedObservationOrigin("heima", "none"))
    if not enabled:
        assert result.origin.origin != "manual"
    direct = result.origin.proof == "direct_authenticated_command"
    assert (result.user_actor is not None) == direct
    offered = {call.call_id for call in (*pending, *(() if first is None else (first,)))}
    assert result.consumed_call_id is None or result.consumed_call_id in offered
    if result.origin.proof == "approved_physical_control":
        assert not pending and first is None and not has_parent
