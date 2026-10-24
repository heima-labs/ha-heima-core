"""Ephemeral Fusion dwell/grace decisions preserve fresh-evidence semantics."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fusion_stability import (
    FusionDeadline,
    FusionStabilityState,
    advance_fusion_stability,
    callback_matches,
    rebase_unaffected_fusion_stability,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    FactRef,
    FusionRule,
    Stability,
    UnanimityStrategy,
)

WHERE = Location("room", room_id="living")


def _rule(stability=None):
    return FusionRule(
        "fusion",
        (FactRef("room.input", WHERE),),
        UnanimityStrategy(1),
        "room.derived",
        WHERE,
        stability,
    )


def _fact(value, confidence=0.7, route="route-a"):
    return build_house_fact(
        fact_type="room.derived",
        value=value if confidence is not None else None,
        where=WHERE,
        when="2026-10-23T12:00:00.000000+00:00",
        source=FactSource("analyzer", "fusion", route_fingerprint=route, correlation_id="cycle"),
        confidence=confidence,
        available=confidence is not None,
    ).fact


def _advance(rule, raw, last, state, now, callback=None):
    return advance_fusion_stability(
        rule,
        raw,
        last,
        state,
        now_seconds=now,
        generation_id="g1",
        callback_token=callback,
    )


def test_instant_true_and_delayed_false_recompute_at_deadline():
    rule = _rule(Stability(to_false=Window(120)))
    state = FusionStabilityState("g1")
    on = _advance(rule, _fact(True), _fact(False), state, 10)
    assert on.commit is not None and on.commit.value is True and on.arm is None
    pending = _advance(rule, _fact(False), on.commit, on.state, 20)
    assert pending.commit is None and pending.arm.due_seconds == 140
    repeat = _advance(rule, _fact(False, 0.4, "new-route"), on.commit, pending.state, 50)
    assert repeat.arm is None and repeat.state.pending == pending.arm
    assert callback_matches(repeat.state, pending.arm.token, "g1")
    due = _advance(
        rule,
        _fact(False, 0.4, "new-route"),
        on.commit,
        repeat.state,
        140,
        callback=pending.arm.token,
    )
    assert due.commit.how.confidence == 0.4
    assert due.commit.how.source.route_fingerprint == "new-route"
    assert due.state.pending is None


def test_pending_cancels_on_return_or_unavailability_and_stale_callback_is_inert():
    rule = _rule(Stability(to_false=Window(120)))
    last = _fact(True)
    pending = _advance(rule, _fact(False), last, FusionStabilityState("g1"), 0)
    returned = _advance(rule, _fact(True), last, pending.state, 5)
    assert returned.commit is None and returned.cancel_token == pending.arm.token
    stale = _advance(rule, _fact(False), last, returned.state, 200, callback=pending.arm.token)
    assert stale.commit is None and stale.arm is None
    second = _advance(rule, _fact(False), last, returned.state, 10)
    missing = _advance(rule, _fact(None, None), last, second.state, 20)
    assert missing.commit is not None and not missing.commit.how.available
    assert missing.cancel_token == second.arm.token


def test_unavailable_grace_retains_last_then_commits_latest_unavailable():
    rule = _rule(Stability(to_false=Window(120), unavailable_grace=Window(30)))
    last = _fact(True)
    grace = _advance(rule, _fact(None, None), last, FusionStabilityState("g1"), 10)
    assert grace.commit is None and grace.arm.kind == "grace"
    assert grace.arm.due_seconds == 40
    repeat = _advance(rule, _fact(None, None, "route-b"), last, grace.state, 25)
    assert repeat.commit is None and repeat.state.grace == grace.arm
    due = _advance(
        rule, _fact(None, None, "route-b"), last, repeat.state, 40, callback=grace.arm.token
    )
    assert due.commit is not None and not due.commit.how.available
    assert due.commit.how.source.route_fingerprint == "route-b"
    assert due.state.grace is None


def test_grace_cancelled_when_fresh_value_returns():
    rule = _rule(Stability(to_false=Window(120), unavailable_grace=Window(30)))
    last = _fact(True)
    grace = _advance(rule, _fact(None, None), last, FusionStabilityState("g1"), 0)
    fresh = _advance(rule, _fact(True, 0.5, "new-route"), last, grace.state, 10)
    assert fresh.cancel_token == grace.arm.token
    assert fresh.commit is not None and fresh.commit.value is True
    assert fresh.state.grace is None


def test_symmetric_dwell_reacquisition_and_exact_value_identity():
    rule = _rule(Window(5))
    start = FusionStabilityState("g1")
    pending = _advance(rule, _fact(True), _fact(None, None), start, 0)
    assert pending.arm.due_seconds == 5
    assert _advance(rule, _fact(True), _fact(None, None), pending.state, 5).commit.value is True
    true_value = _fact(True)
    one = _advance(rule, _fact(1), true_value, start, 0)
    assert one.commit is None and one.arm is not None


def test_same_value_epistemic_change_commits_without_new_dwell():
    rule = _rule(Window(5))
    last = _fact(True, 0.7, "old")
    same = _advance(rule, _fact(True, 0.4, "new"), last, FusionStabilityState("g1"), 0)
    assert same.commit is not None and same.arm is None
    unchanged = _advance(rule, _fact(True, 0.7, "old"), last, same.state, 1)
    assert unchanged.commit is None


def test_generation_token_and_time_validation():
    rule = _rule(Window(5))
    pending = _advance(rule, _fact(True), None, FusionStabilityState("g1"), 0)
    assert not callback_matches(pending.state, pending.arm.token, "g2")
    with pytest.raises(ValueError, match="monotonic"):
        _advance(rule, _fact(True), None, pending.state, float("nan"))


@pytest.mark.parametrize("kind", ["dwell", "grace"])
def test_unaffected_fusion_cutover_preserves_deadline_and_fences_old_callback(kind):
    old = FusionDeadline(kind, 123.0, 7, "g1")
    state = (
        FusionStabilityState("g1", 7, False, pending=old)
        if kind == "dwell"
        else FusionStabilityState("g1", 7, grace=old)
    )
    rebased = rebase_unaffected_fusion_stability(state, "g2")
    new_deadline = rebased.pending if kind == "dwell" else rebased.grace
    assert rebased.generation_id == "g2"
    assert rebased.next_token == 7
    assert rebased.pending_value == state.pending_value
    assert new_deadline == replace(old, generation_id="g2")
    assert not callback_matches(rebased, old.token, "g1")
    assert callback_matches(rebased, old.token, "g2")
    assert callback_matches(state, old.token, "g1")


def test_fusion_cutover_rejects_mixed_or_stale_generation_state():
    pending = FusionDeadline("dwell", 123.0, 7, "g1")
    grace = FusionDeadline("grace", 124.0, 8, "g1")
    with pytest.raises(ValueError, match="different generation"):
        rebase_unaffected_fusion_stability(FusionStabilityState("g1"), "g1")
    with pytest.raises(ValueError, match="together"):
        rebase_unaffected_fusion_stability(
            FusionStabilityState("g1", 8, pending=pending, grace=grace), "g2"
        )
    with pytest.raises(ValueError, match="another generation"):
        rebase_unaffected_fusion_stability(
            FusionStabilityState("g1", 7, pending=replace(pending, generation_id="old")),
            "g2",
        )
    assert rebase_unaffected_fusion_stability(
        FusionStabilityState("g1", 3), "g2"
    ) == FusionStabilityState("g2", 3)


@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=1000), st.floats(min_value=1, max_value=500))
def test_property_fusion_cutover_preserves_due_time_and_token(token, due):
    pending = FusionDeadline("dwell", due, token, "old")
    result = rebase_unaffected_fusion_stability(
        FusionStabilityState("old", token, True, pending), "new"
    )
    assert result.pending is not None
    assert (result.pending.due_seconds, result.pending.token) == (due, token)
    assert result.pending_value is True


@settings(max_examples=20)
@given(st.floats(min_value=0, max_value=500, allow_nan=False))
def test_property_repeat_does_not_extend_dwell(start):
    rule = _rule(Window(10))
    pending = _advance(rule, _fact(True), None, FusionStabilityState("g1"), start)
    repeat = _advance(rule, _fact(True), None, pending.state, start + 5)
    assert repeat.state.pending.due_seconds == pending.arm.due_seconds
