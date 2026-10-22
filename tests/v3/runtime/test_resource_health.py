"""A4 bounded cycle resource samples and slow-path publication."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.runtime_resource_health import (
    RuntimeResourceProbeSnapshot,
)
from custom_components.heima.v3.runtime.resource_health import RuntimeResourceHealthOwner


def portable_probe(at: int = 10):
    return RuntimeResourceProbeSnapshot(
        at,
        "portable",
        frozenset({"process_cpu_time"}),
        None,
        None,
        None,
        None,
        2_000_000_000,
        (),
        None,
        None,
    )


def test_one_sample_per_completed_cycle_and_abort_is_not_counted():
    owner = RuntimeResourceHealthOwner()
    start = owner.begin_cycle(0, 0)
    with pytest.raises(RuntimeError, match="already active"):
        owner.begin_cycle(1, 1)
    owner.complete_cycle(start, 100, 40)
    aborted = owner.begin_cycle(200, 60)
    owner.abort_cycle(aborted)
    snapshot = owner.publish(300)
    assert snapshot.completed_cycle_count == 1
    assert snapshot.recent_cycle_latencies_ns == (100,)
    assert snapshot.latency_p50_ns == snapshot.latency_p95_ns == 100
    assert snapshot.recent_engine_cpu_usage == 0.4


def test_probe_failure_retains_last_complete_snapshot_and_marks_stale():
    owner = RuntimeResourceHealthOwner()
    first = portable_probe()
    owner.accept_probe(first)
    ready = owner.publish(10)
    assert ready.probe is first and not ready.probe_stale
    owner.probe_failed("read_error")
    stale = owner.publish(11)
    assert stale.probe is first and stale.probe_stale
    assert stale.last_probe_failure == "read_error"
    owner.accept_probe(portable_probe(12))
    assert owner.publish(12).last_probe_failure is None


def test_bounded_ring_and_slow_percentiles():
    owner = RuntimeResourceHealthOwner()
    for index in range(130):
        start_ns = index * 1000
        start = owner.begin_cycle(start_ns, index * 100)
        owner.complete_cycle(start, start_ns + index + 1, index * 100 + 50)
    snapshot = owner.publish(130_000)
    assert snapshot.completed_cycle_count == 128
    assert snapshot.recent_cycle_latencies_ns[0] == 3
    assert snapshot.recent_cycle_latencies_ns[-1] == 130
    assert snapshot.latency_p50_ns == 66
    assert snapshot.latency_p95_ns == 124
    assert snapshot.recent_engine_cpu_usage is not None
    assert snapshot.recent_engine_cpu_usage < 0.1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"effective_cpu_capacity": 0.0, "capabilities": frozenset({"effective_cpu_capacity"})},
        {"process_rss_bytes": 1, "capabilities": frozenset()},
        {
            "cgroup_memory_events": (("oom", -1),),
            "capabilities": frozenset({"cgroup_memory_events"}),
        },
    ],
)
def test_probe_rejects_inconsistent_or_invalid_capability(kwargs):
    fields = dict(
        captured_monotonic_ns=1,
        source="portable",
        capabilities=frozenset(),
        effective_cpu_capacity=None,
        enforceable_memory_limit_bytes=None,
        cgroup_memory_current_bytes=None,
        process_rss_bytes=None,
        cumulative_process_cpu_ns=None,
        cgroup_memory_events=(),
        cpu_pressure_avg10=None,
        memory_pressure_avg10=None,
    )
    fields.update(kwargs)
    with pytest.raises(ValueError):
        RuntimeResourceProbeSnapshot(**fields)


@settings(max_examples=40)
@given(st.lists(st.integers(min_value=1, max_value=1000), min_size=1, max_size=140))
def test_recent_window_count_never_exceeds_128(latencies):
    owner = RuntimeResourceHealthOwner()
    for index, latency in enumerate(latencies):
        start_ns = index * 2000
        start = owner.begin_cycle(start_ns, index * 1000)
        owner.complete_cycle(start, start_ns + latency, index * 1000 + 100)
    snapshot = owner.publish(len(latencies) * 2000)
    assert snapshot.completed_cycle_count == min(128, len(latencies))
    assert snapshot.latency_p50_ns is not None
    assert min(latencies[-128:]) <= snapshot.latency_p50_ns <= max(latencies[-128:])
