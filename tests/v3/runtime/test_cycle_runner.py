"""One Layer-0/1 cycle instant, pinned state generation and prior view."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.calendar_views import CalendarViewRequirement
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.cycle_runner import Layer01CycleRunner
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import InactiveProducerGeneration
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from tests.v3.runtime.test_state_acceptance import CLAIM, generation

ANCHOR = datetime(2026, 10, 22, tzinfo=UTC)


class Source:
    def __init__(self, samples):
        self.samples = iter(samples)

    def sample(self):
        return next(self.samples)


class Timer:
    def call_later(self, _seconds, _callback):
        raise AssertionError("No policy job belongs to this cycle runner test")


def setup(
    wall_offsets=(0, 1),
    monotonic_ns=(0, 1_000_000_000),
    *,
    declared=(),
    finish=None,
    clock_floor=None,
    state_floor=None,
):
    prepared = generation()
    active = {"value": prepared}

    def read_active():
        return active["value"]

    port = prepared.bind(CLAIM, read_active)
    states = StateAcceptanceCoordinator(
        read_active, lambda _diagnostics: None, last_cycle_when=state_floor
    )
    comparisons = []
    source = Source(
        tuple(
            ClockSample(format_instant(ANCHOR + timedelta(seconds=wall)), mono)
            for wall, mono in zip(wall_offsets, monotonic_ns, strict=True)
        )
    )
    clock = TimingClock(
        CycleClock(clock_floor), source, AtJobScheduler(Timer()), comparisons.append, lambda _: None
    )
    previous = PreviousCycleOwner(declared)
    return (
        Layer01CycleRunner(clock, states, previous, finish or (lambda _tick: None)),
        states,
        previous,
        port,
        active,
        comparisons,
    )


def test_successful_cycle_seals_only_final_state_after_intake_barrier():
    prepared = generation()
    fact = (
        prepared.bind(CLAIM, lambda: prepared)
        .build(value="on", when=format_instant(ANCHOR), correlation_id="cycle", confidence=1)
        .fact
    )
    state_key = fact_identity_key(fact)
    runner, states, previous, port, _active, _comparisons = setup(declared=(state_key,))
    first = runner.begin("origin-1")
    assert first.previous.read(state_key) is None
    barrier = runner.capture_after_intake(first)
    transition = states.accept(first.state, port, value="on", confidence=1)
    assert transition is not None
    completed = runner.complete(first, ((state_key, transition.fact),))
    assert completed.input_barrier is barrier
    assert completed.max_append_ordinal == 1
    assert previous.snapshot().read(state_key) is transition.fact

    second = runner.begin("origin-2")
    assert second.previous.read(state_key) is transition.fact
    assert states.accept(second.state, port, value="on", confidence=1) is None
    runner.capture_after_intake(second)
    next_completed = runner.complete(second, ((state_key, transition.fact),))
    assert next_completed.max_append_ordinal == 0
    assert second.previous.read(state_key) is transition.fact


def test_runner_binds_first_cycle_to_clock_durable_floor_and_rejects_mismatch():
    floor = format_instant(ANCHOR - timedelta(seconds=1))
    runner, states, _, port, _, _ = setup(clock_floor=floor)
    lease = runner.begin("first")
    assert lease.tick.previous_when == floor
    assert lease.state.previous_when == floor
    with pytest.raises(ValueError, match="cycle interval"):
        states.accept(lease.state, port, value="old", confidence=1, when=floor)
    runner.abort(lease)

    mismatched, _, _, _, _, _ = setup(clock_floor=floor, state_floor=format_instant(ANCHOR))
    with pytest.raises(ValueError, match="lower bound differs"):
        mismatched.begin("mismatch")


def test_missing_final_or_barrier_cannot_complete_and_abort_keeps_old_snapshot():
    runner, states, previous, port, _active, _comparisons = setup(declared=())
    lease = runner.begin("origin")
    transition = states.accept(lease.state, port, value="on", confidence=1)
    assert transition is not None
    with pytest.raises(ValueError, match="cover every declared"):
        runner.complete(lease, ((fact_identity_key(transition.fact), None),))
    with pytest.raises(RuntimeError, match="captured intake"):
        runner.complete(lease, ())
    assert previous.snapshot().records == {}
    runner.abort(lease)
    with pytest.raises(RuntimeError, match="no longer active"):
        runner.capture_after_intake(lease)
    next_lease = runner.begin("next")
    runner.abort(next_lease)


def test_generation_swap_before_completion_fails_closed():
    runner, states, previous, port, active, _comparisons = setup()
    lease = runner.begin("origin")
    runner.capture_after_intake(lease)
    active["value"] = generation("next")
    with pytest.raises(InactiveProducerGeneration):
        states.accept(lease.state, port, value="on", confidence=1)
    with pytest.raises(InactiveProducerGeneration):
        runner.complete(lease, ())
    assert previous.snapshot().records == {}
    runner.abort(lease)


def test_previous_declarations_cannot_change_mid_cycle():
    runner, _states, previous, _port, _active, _comparisons = setup()
    lease = runner.begin("origin")
    runner.capture_after_intake(lease)
    previous.activate((), frozenset())
    with pytest.raises(RuntimeError, match="declarations changed"):
        runner.complete(lease, ())
    assert lease.previous.records == {}
    runner.abort(lease)


def test_clock_correction_intent_uses_same_cycle_clock_without_durable_claim():
    finished = []
    runner, _states, _previous, _port, _active, comparisons = setup(
        wall_offsets=(0, 10), monotonic_ns=(0, 1_000_000_000), finish=finished.append
    )
    first = runner.begin("one")
    runner.capture_after_intake(first)
    runner.complete(first, ())
    second = runner.begin("two")
    assert second.tick.comparison.discontinuity == "forward"
    assert second.tick.comparison.gap is not None
    assert comparisons[-1] is second.tick.comparison
    assert finished == [first.tick, second.tick]
    runner.abort(second)


def test_failed_clock_gap_handoff_never_opens_a_cycle():
    attempts = 0

    def finish(_tick):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("clock gap queue failed")

    runner, _states, _previous, _port, _active, _comparisons = setup(finish=finish)
    with pytest.raises(RuntimeError, match="clock gap queue failed"):
        runner.begin("first")
    second = runner.begin("second")
    assert second.state.cycle_id == 1
    runner.abort(second)


def test_calendar_view_requires_active_lease_and_captured_intake_barrier():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    timeline = CalendarTimeline(("calendar.home",), ZoneInfo("UTC"))
    timeline.replace_failure("calendar.home")
    requirements = (CalendarViewRequirement("guest", "calendar.home", Window(3600)),)
    lease = runner.begin("calendar")
    with pytest.raises(RuntimeError, match="captured intake barrier"):
        runner.frozen_calendar_view(lease, requirements, timeline)
    barrier = runner.capture_after_intake(lease)
    frozen = runner.frozen_calendar_view(lease, requirements, timeline)
    assert frozen.barrier is barrier
    assert frozen.active("guest").status == "failed"
    runner.complete(lease, ())
    with pytest.raises(RuntimeError, match="no longer active"):
        runner.frozen_calendar_view(lease, requirements, timeline)


@given(st.integers(min_value=1, max_value=7))
@settings(max_examples=7)
def test_generated_empty_cycles_have_strict_instants_and_no_previous_fact(count):
    runner, _states, _previous, _port, _active, _comparisons = setup(
        wall_offsets=(0,) * count,
        monotonic_ns=tuple(range(count)),
    )
    instants = []
    for number in range(count):
        lease = runner.begin(f"origin-{number}")
        instants.append(lease.tick.when)
        runner.capture_after_intake(lease)
        completed = runner.complete(lease, ())
        assert completed.max_append_ordinal == 0
    assert instants == sorted(set(instants))
