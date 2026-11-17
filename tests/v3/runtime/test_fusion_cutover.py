"""Layer-2 cutover transfers only unaffected Fusion runtime state."""

from dataclasses import dataclass

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.deadlines import Unrepresentable
from custom_components.heima.v3.runtime.clock import ExecutionClockReading
from custom_components.heima.v3.runtime.fusion_cutover import apply_fusion_stability_cutover
from custom_components.heima.v3.runtime.fusion_deadline_jobs import (
    apply_fusion_deadline_decision,
)
from custom_components.heima.v3.runtime.fusion_stability import (
    FusionDeadline,
    FusionStabilityDecision,
    FusionStabilityState,
)
from custom_components.heima.v3.runtime.registry_impact import Layer2CutoverPlan
from custom_components.heima.v3.runtime.timing import AtJobScheduler

CLOCK = ExecutionClockReading(
    "2026-10-24T12:00:00.000000+00:00", "2026-10-24T12:00:00.000000+00:00"
)


@dataclass
class _Handle:
    callback: object
    cancelled: bool = False

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.callback()


class _Timer:
    def __init__(self):
        self.handles = []

    def call_later(self, seconds, callback):
        handle = _Handle(callback)
        self.handles.append((seconds, handle))
        return handle


def _plan(*, retain=(), cancel=()):
    return Layer2CutoverPlan(
        (),
        frozenset(),
        frozenset(cancel),
        frozenset(retain),
        frozenset(cancel),
        frozenset(),
        frozenset(),
        False,
        False,
        frozenset(),
    )


def _arm(scheduler, fusion_id, deadline):
    apply_fusion_deadline_decision(
        scheduler,
        fusion_id,
        FusionStabilityDecision(FusionStabilityState("g1"), arm=deadline),
        now_seconds=10.0,
        clock=CLOCK,
        callback=lambda _deadline: None,
    )


def test_cutover_cancels_impacted_rule_and_rearms_unchanged_one():
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    old_a = FusionDeadline("dwell", 20.0, 3, "g1")
    old_b = FusionDeadline("grace", 25.0, 4, "g1")
    _arm(scheduler, "a", old_a)
    _arm(scheduler, "b", old_b)
    old = {
        "a": FusionStabilityState("g1", 3, True, pending=old_a),
        "b": FusionStabilityState("g1", 4, grace=old_b),
    }
    delivered = []
    result = apply_fusion_stability_cutover(
        old,
        _plan(retain=("a",), cancel=("b",)),
        scheduler,
        "g2",
        now_seconds=12.0,
        clock=CLOCK,
        on_deadline=lambda fusion_id, deadline: delivered.append((fusion_id, deadline)),
    )
    assert result.unrepresentable == ()
    assert tuple(result.runtime) == ("a",)
    assert result.runtime["a"].pending == FusionDeadline("dwell", 20.0, 3, "g2")
    assert timer.handles[0][1].cancelled and timer.handles[1][1].cancelled
    timer.handles[0][1].fire()
    timer.handles[1][1].fire()
    assert delivered == []
    timer.handles[2][1].fire()
    assert delivered == [("a", FusionDeadline("dwell", 20.0, 3, "g2"))]
    with pytest.raises(TypeError):
        result.runtime["b"] = old["b"]


def test_cutover_rejects_overlap_and_unaccounted_old_state():
    scheduler = AtJobScheduler(_Timer())
    with pytest.raises(ValueError, match="cancel a retained"):
        apply_fusion_stability_cutover(
            {},
            _plan(retain=("a",), cancel=("a",)),
            scheduler,
            "g2",
            now_seconds=0.0,
            clock=CLOCK,
            on_deadline=lambda *_: None,
        )
    with pytest.raises(ValueError, match="omits"):
        apply_fusion_stability_cutover(
            {"a": FusionStabilityState("g1")},
            _plan(),
            scheduler,
            "g2",
            now_seconds=0.0,
            clock=CLOCK,
            on_deadline=lambda *_: None,
        )


def test_one_unrepresentable_retained_deadline_does_not_drop_another():
    near_end = ExecutionClockReading(
        "9999-12-31T23:59:59.000000+00:00", "9999-12-31T23:59:59.000000+00:00"
    )
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    old = {
        "a": FusionStabilityState("g1", 1, True, FusionDeadline("dwell", 3.0, 1, "g1")),
        "b": FusionStabilityState("g1", 2, True, FusionDeadline("dwell", 0.5, 2, "g1")),
    }
    result = apply_fusion_stability_cutover(
        old,
        _plan(retain=("a", "b")),
        scheduler,
        "g2",
        now_seconds=0.0,
        clock=near_end,
        on_deadline=lambda *_: None,
    )
    assert len(result.unrepresentable) == 1
    assert result.unrepresentable[0][0] == "a"
    assert isinstance(result.unrepresentable[0][1], Unrepresentable)
    assert result.runtime["a"] == FusionStabilityState("g2", 1)
    assert result.runtime["b"].pending == FusionDeadline("dwell", 0.5, 2, "g2")
    assert len(scheduler.pending_jobs) == 1


@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=100), st.floats(min_value=1, max_value=200))
def test_property_cutover_preserves_retained_token_and_due(token, due):
    scheduler = AtJobScheduler(_Timer())
    deadline = FusionDeadline("dwell", 10 + due, token, "g1")
    old = {"a": FusionStabilityState("g1", token, True, pending=deadline)}
    result = apply_fusion_stability_cutover(
        old,
        _plan(retain=("a",)),
        scheduler,
        "g2",
        now_seconds=10.0,
        clock=CLOCK,
        on_deadline=lambda *_: None,
    )
    retained = result.runtime["a"]
    assert retained.pending is not None
    assert (retained.pending.token, retained.pending.due_seconds) == (token, 10 + due)
    assert retained.generation_id == "g2"
