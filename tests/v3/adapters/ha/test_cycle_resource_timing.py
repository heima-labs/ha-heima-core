"""A4 timing starts at meaningful intake and ends after result commit."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.cycle_resource_timing import HACycleResourceTiming
from custom_components.heima.v3.runtime.resource_health import RuntimeResourceHealthOwner


class Clock:
    def __init__(self, values):
        self.values = iter(values)
        self.reads = 0

    def __call__(self):
        self.reads += 1
        return next(self.values)


def test_equal_when_events_in_one_cycle_make_one_sample_after_commit():
    owner = RuntimeResourceHealthOwner()
    wall = Clock((10, 110))
    cpu = Clock((20, 60))
    timing = HACycleResourceTiming(owner, monotonic_ns=wall, process_cpu_ns=cpu)
    timing.open_cycle(1)
    timing.accepted_meaningful_event(1)
    timing.accepted_meaningful_event(1)
    assert owner.publish(50).completed_cycle_count == 0
    timing.complete_after_result_commit(1)
    snapshot = owner.publish(110)
    assert snapshot.recent_cycle_latencies_ns == (100,)
    assert snapshot.recent_engine_cpu_usage == 0.4
    assert wall.reads == cpu.reads == 2


def test_empty_and_aborted_cycles_contribute_no_sample():
    owner = RuntimeResourceHealthOwner()
    clock = Clock((1, 1))
    timing = HACycleResourceTiming(owner, monotonic_ns=clock, process_cpu_ns=clock)
    timing.open_cycle(1)
    timing.complete_after_result_commit(1)
    assert clock.reads == 0
    timing.open_cycle(2)
    timing.accepted_meaningful_event(2)
    timing.abort_cycle(2)
    assert owner.publish(3).completed_cycle_count == 0
    assert clock.reads == 2


def test_cycle_identity_and_active_guard_block_cross_cycle_completion():
    owner = RuntimeResourceHealthOwner()
    timing = HACycleResourceTiming(owner, monotonic_ns=lambda: 1, process_cpu_ns=lambda: 1)
    timing.open_cycle(1)
    with pytest.raises(RuntimeError, match="already open"):
        timing.open_cycle(2)
    with pytest.raises(RuntimeError, match="not current"):
        timing.complete_after_result_commit(2)
    timing.abort_cycle(1)
    with pytest.raises(RuntimeError, match="not current"):
        timing.accepted_meaningful_event(1)
    with pytest.raises(ValueError):
        timing.open_cycle(-1)


@settings(max_examples=25)
@given(st.integers(min_value=1, max_value=20))
def test_repeated_meaningful_events_still_contribute_one_sample(count):
    owner = RuntimeResourceHealthOwner()
    wall = Clock((10, 20))
    cpu = Clock((10, 15))
    timing = HACycleResourceTiming(owner, monotonic_ns=wall, process_cpu_ns=cpu)
    timing.open_cycle(1)
    for _ in range(count):
        timing.accepted_meaningful_event(1)
    timing.complete_after_result_commit(1)
    assert owner.publish(20).completed_cycle_count == 1
    assert wall.reads == cpu.reads == 2
