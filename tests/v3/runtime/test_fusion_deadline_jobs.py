"""Fusion dwell/grace intents arm cancellable Layer-0 elapsed jobs."""

from dataclasses import dataclass

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.deadlines import Unrepresentable
from custom_components.heima.v3.runtime.clock import ExecutionClockReading
from custom_components.heima.v3.runtime.fusion_deadline_jobs import (
    apply_fusion_deadline_decision,
    plan_fusion_deadline_job,
    settle_fusion_deadline_decision,
)
from custom_components.heima.v3.runtime.fusion_stability import (
    FusionDeadline,
    FusionStabilityDecision,
    FusionStabilityState,
)
from custom_components.heima.v3.runtime.timing import AtJobScheduler

CLOCK = ExecutionClockReading(
    "2026-10-23T12:00:00.000000+00:00", "2026-10-23T12:00:00.000000+00:00"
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


def _decision(arm=None, cancel=None):
    return FusionStabilityDecision(FusionStabilityState("g1"), cancel_token=cancel, arm=arm)


def test_planner_uses_elapsed_due_from_paired_cycle_clock():
    deadline = FusionDeadline("dwell", 130.0, 2, "g1")
    job = plan_fusion_deadline_job("fusion", deadline, now_seconds=10.0, clock=CLOCK)
    assert (job.owner, job.job_id, job.basis, job.label) == (
        "layer2.fusion",
        "fusion",
        "elapsed",
        "dwell",
    )
    assert job.due == "2026-10-23T12:02:00.000000+00:00"


def test_adapter_replaces_arm_and_passes_captured_token_to_owner():
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    delivered = []
    first = FusionDeadline("dwell", 20.0, 1, "g1")
    second = FusionDeadline("grace", 30.0, 2, "g1")
    assert (
        apply_fusion_deadline_decision(
            scheduler,
            "fusion",
            _decision(first),
            now_seconds=10.0,
            clock=CLOCK,
            callback=delivered.append,
        )
        is None
    )
    assert (
        apply_fusion_deadline_decision(
            scheduler,
            "fusion",
            _decision(second, cancel=1),
            now_seconds=10.0,
            clock=CLOCK,
            callback=delivered.append,
        )
        is None
    )
    assert timer.handles[0][1].cancelled
    timer.handles[0][1].fire()
    assert delivered == []
    timer.handles[1][1].fire()
    assert delivered == [second]
    assert scheduler.pending_jobs == ()


def test_cancel_without_replacement_removes_deadline():
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    first = FusionDeadline("dwell", 20.0, 1, "g1")
    apply_fusion_deadline_decision(
        scheduler,
        "fusion",
        _decision(first),
        now_seconds=10.0,
        clock=CLOCK,
        callback=lambda _deadline: None,
    )
    apply_fusion_deadline_decision(
        scheduler,
        "fusion",
        _decision(cancel=1),
        now_seconds=10.0,
        clock=CLOCK,
        callback=lambda _deadline: None,
    )
    assert scheduler.pending_jobs == ()
    assert timer.handles[0][1].cancelled


def test_unrepresentable_due_does_not_leave_an_arm():
    near_end = ExecutionClockReading(
        "9999-12-31T23:59:59.000000+00:00", "9999-12-31T23:59:59.000000+00:00"
    )
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    result = apply_fusion_deadline_decision(
        scheduler,
        "fusion",
        _decision(FusionDeadline("dwell", 2.0, 1, "g1")),
        now_seconds=0.0,
        clock=near_end,
        callback=lambda _deadline: None,
    )
    assert isinstance(result, Unrepresentable)
    assert scheduler.pending_jobs == ()


def test_unrepresentable_replacement_cancels_old_timer_and_drops_pending_state():
    near_end = ExecutionClockReading(
        "9999-12-31T23:59:59.000000+00:00", "9999-12-31T23:59:59.000000+00:00"
    )
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    old = FusionDeadline("dwell", 0.5, 1, "g1")
    apply_fusion_deadline_decision(
        scheduler,
        "fusion",
        _decision(old),
        now_seconds=0.0,
        clock=near_end,
        callback=lambda _deadline: None,
    )
    assert len(scheduler.pending_jobs) == 1
    new = FusionDeadline("dwell", 3.0, 2, "g1")
    state = FusionStabilityState("g1", 2, pending_value=True, pending=new)
    settlement = settle_fusion_deadline_decision(
        scheduler,
        "fusion",
        FusionStabilityDecision(state, cancel_token=1, arm=new),
        now_seconds=0.0,
        clock=near_end,
        callback=lambda _deadline: None,
    )
    assert isinstance(settlement.unrepresentable, Unrepresentable)
    assert settlement.state == FusionStabilityState("g1", 2)
    assert scheduler.pending_jobs == ()
    assert timer.handles[0][1].cancelled


def test_successful_settlement_keeps_the_exact_pending_state():
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    arm = FusionDeadline("dwell", 2.0, 1, "g1")
    state = FusionStabilityState("g1", 1, pending_value=True, pending=arm)
    settlement = settle_fusion_deadline_decision(
        scheduler,
        "fusion",
        FusionStabilityDecision(state, arm=arm),
        now_seconds=0.0,
        clock=CLOCK,
        callback=lambda _deadline: None,
    )
    assert settlement.unrepresentable is None
    assert settlement.state is state
    assert len(scheduler.pending_jobs) == 1


def test_planner_rejects_expired_or_invalid_arm():
    deadline = FusionDeadline("dwell", 10.0, 1, "g1")
    for now in (10.0, 11.0, float("nan")):
        with pytest.raises(ValueError):
            plan_fusion_deadline_job("fusion", deadline, now_seconds=now, clock=CLOCK)


@settings(max_examples=20)
@given(st.floats(min_value=0.001, max_value=3600, allow_nan=False))
def test_property_positive_delay_is_not_armed_early(delay):
    timer = _Timer()
    scheduler = AtJobScheduler(timer)
    deadline = FusionDeadline("dwell", 10.0 + delay, 1, "g1")
    apply_fusion_deadline_decision(
        scheduler,
        "fusion",
        _decision(deadline),
        now_seconds=10.0,
        clock=CLOCK,
        callback=lambda _deadline: None,
    )
    assert timer.handles[0][0] >= delay - 0.000001
