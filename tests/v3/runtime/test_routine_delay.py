"""Process-local room-vacancy delay: cancellation, suspension and single delivery."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import LearnedWindow, Window
from custom_components.heima.v3.runtime.clock import ExecutionClockReading
from custom_components.heima.v3.runtime.routine_decision import (
    RoutineMember,
    RoutinePlan,
)
from custom_components.heima.v3.runtime.routine_delay import RoutineDelayOwner
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from tests.v3.runtime.test_at_job_scheduler import FakeTimer

ROOM = Location("room", room_id="lab")
CASA = Location("casa")
BASE = datetime(2026, 1, 1, tzinfo=UTC)


def instant(seconds: float) -> str:
    return format_instant(BASE + timedelta(seconds=seconds))


def plan(seed: float = 60) -> RoutinePlan:
    return RoutinePlan(
        "routine",
        "routine.actuation_bundle",
        "1",
        ROOM,
        "present",
        "absent",
        CASA,
        (RoutineMember("lamp", "on_off", False),),
        "fingerprint",
        LearnedWindow(Window(seed), "occupancy", ROOM, Window(60), Window(3600)),
        "light_state.power_off.room_vacancy_return_delay.v1",
    )


def owner(start: float = 0) -> tuple[RoutineDelayOwner, FakeTimer, list[str]]:
    timer = FakeTimer()
    timer.now = start
    requests: list[str] = []

    def clock():
        return ExecutionClockReading(instant(timer.now), instant(timer.now))

    return (
        RoutineDelayOwner(AtJobScheduler(timer), clock, lambda: requests.append("due")),
        timer,
        requests,
    )


def observe(
    delay: RoutineDelayOwner,
    routine: RoutinePlan,
    at: float,
    *,
    state: str | None = "absent",
    available: bool = True,
    signature: tuple[object, ...] = ("same",),
) -> str | None:
    return delay.observe(
        routine,
        "generation",
        state=state,
        available=available,
        now=instant(at),
        signature=signature,
    )


def test_due_is_single_delivery_and_veto_needs_relevant_fresh_change():
    delay, timer, requests = owner()
    routine = plan()
    assert observe(delay, routine, 0) is None
    timer.advance(59.999)
    assert requests == []
    assert observe(delay, routine, 59.999) is None
    timer.advance(0.001)
    assert requests == ["due"]
    action = observe(delay, routine, 60)
    assert isinstance(action, str)
    delay.veto(routine, "generation", ("same",))
    assert observe(delay, routine, 61) is None
    assert observe(delay, routine, 61, signature=("guard_changed",)) == action
    delay.consume(routine, "generation")
    assert observe(delay, routine, 62, signature=("another",)) is None
    timer.advance(100)
    assert requests == ["due"]


def test_reaction_successor_cancels_only_predecessor_future_job():
    delay, timer, requests = owner()
    changed = plan()
    untouched = replace(changed, reaction_id="other")
    assert observe(delay, changed, 0) is None
    assert observe(delay, untouched, 0) is None
    delay.cancel_reactions(frozenset({"routine"}))
    assert ("routine", "generation") not in delay._occurrences
    assert ("other", "generation") in delay._occurrences
    timer.advance(60)
    assert requests == ["due"]


def test_present_cancels_and_new_absence_gets_new_full_wait():
    delay, timer, requests = owner()
    routine = plan()
    observe(delay, routine, 0)
    assert observe(delay, routine, 30, state="present") is None
    timer.advance(60)
    assert requests == []
    observe(delay, routine, 60)
    timer.advance(59)
    assert requests == []
    timer.advance(1)
    assert requests == ["due"]
    assert observe(delay, routine, 120) is not None


def test_retain_automatic_cancels_obsolete_pair_and_keeps_current_pair():
    delay, timer, requests = owner()
    routine = plan()
    observe(delay, routine, 0)
    delay.observe(
        routine,
        "successor",
        state="absent",
        available=True,
        now=instant(0),
        signature=("same",),
    )
    old = delay._occurrences[("routine", "generation")]
    current = delay._occurrences[("routine", "successor")]
    delay.retain_automatic(frozenset({("routine", "successor")}))
    assert ("routine", "generation") not in delay._occurrences
    assert delay._occurrences[("routine", "successor")] is current
    assert {job.job_id for job in delay._scheduler.pending_jobs} == {current.job_id}
    delay._due(("routine", "generation"), old.action_id, old.due, old.revision)
    assert requests == []
    timer.advance(60)
    assert requests == ["due"]


def test_action_identity_changes_for_a_new_absence_occurrence():
    delay, timer, _ = owner()
    routine = plan()
    observe(delay, routine, 0)
    first = observe(delay, routine, 60)
    assert first is not None
    observe(delay, routine, 61, state="present")
    observe(delay, routine, 62)
    second = observe(delay, routine, 122)
    assert second is not None and second != first
    timer.advance(122)


@pytest.mark.parametrize("invalid", ["id", "due", "revision", "disarmed", "suspended", "executed"])
def test_stale_or_inactive_due_callback_cannot_request_cycle(invalid):
    delay, _, requests = owner()
    routine = plan()
    observe(delay, routine, 0)
    current = delay._occurrences[("routine", "generation")]
    action_id, due, revision = current.action_id, current.due, current.revision
    if invalid == "id":
        action_id = "old-action"
    elif invalid == "due":
        due = instant(61)
    elif invalid == "revision":
        revision -= 1
    elif invalid == "disarmed":
        current.armed = False
    elif invalid == "suspended":
        current.suspended = True
    else:
        current.executed = True
    delay._due(("routine", "generation"), action_id, due, revision)
    assert requests == []


def test_due_callback_retires_its_arm_before_requesting_a_cycle():
    delay, _, requests = owner()
    routine = plan()
    observe(delay, routine, 0)
    current = delay._occurrences[("routine", "generation")]
    callback = ("routine", "generation"), current.action_id, current.due, current.revision
    delay._due(*callback)
    delay._due(*callback)
    assert requests == ["due"]


def test_unavailable_suspends_and_compatible_requalification_keeps_elapsed():
    delay, timer, requests = owner()
    routine = plan()
    observe(delay, routine, 0)
    assert observe(delay, routine, 30, available=False) is None
    revision = delay._occurrences[("routine", "generation")].revision
    assert observe(delay, routine, 31, available=False) is None
    assert delay._occurrences[("routine", "generation")].revision == revision
    timer.advance(70)
    assert requests == []
    assert observe(delay, routine, 70) is not None
    assert requests == []


def test_restart_does_not_replay_and_first_absent_waits_full_seed():
    old, timer, old_requests = owner()
    routine = plan()
    observe(old, routine, 0)
    old.cancel(routine, "generation")
    restarted, new_timer, requests = owner(40)
    assert observe(restarted, routine, 40) is None
    new_timer.advance(59)
    assert requests == []
    new_timer.advance(1)
    assert requests == ["due"]
    assert observe(restarted, routine, 100) is not None
    assert old_requests == []
    timer.advance(100)
    assert old_requests == []


@pytest.mark.parametrize("seed", [60, 60.001, 3600])
def test_window_boundaries(seed):
    routine = plan(seed)
    assert routine.delay_window is not None
    assert routine.delay_window.minimum.seconds <= routine.delay_window.seed.seconds
    assert routine.delay_window.seed.seconds <= routine.delay_window.maximum.seconds


@given(st.integers(min_value=60, max_value=3600))
def test_due_action_identity_is_stable_for_every_allowed_seed(seed):
    delay, _, _ = owner()
    routine = plan(seed)
    assert observe(delay, routine, 0) is None
    assert observe(delay, routine, seed - 1) is None
    action = observe(delay, routine, seed)
    assert action is not None
    assert observe(delay, routine, seed + 1) == action
