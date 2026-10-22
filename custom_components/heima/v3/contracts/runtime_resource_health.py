"""Read-only Layer-0 resource measurements, never house facts or action inputs."""

from dataclasses import dataclass
from typing import Literal

type ResourceCapability = Literal[
    "effective_cpu_capacity",
    "enforceable_memory_limit",
    "cgroup_memory_current",
    "process_rss",
    "process_cpu_time",
    "cgroup_memory_events",
    "cpu_pressure",
    "memory_pressure",
]
type ProbeSource = Literal["linux_cgroup_v2", "portable"]


@dataclass(frozen=True, slots=True)
class RuntimeResourceProbeSnapshot:
    captured_monotonic_ns: int
    source: ProbeSource
    capabilities: frozenset[ResourceCapability]
    effective_cpu_capacity: float | None
    enforceable_memory_limit_bytes: int | None
    cgroup_memory_current_bytes: int | None
    process_rss_bytes: int | None
    cumulative_process_cpu_ns: int | None
    cgroup_memory_events: tuple[tuple[str, int], ...]
    cpu_pressure_avg10: float | None
    memory_pressure_avg10: float | None

    def __post_init__(self) -> None:
        if type(self.captured_monotonic_ns) is not int or self.captured_monotonic_ns < 0:
            raise ValueError("Resource probe needs monotonic time")
        if self.source not in ("linux_cgroup_v2", "portable"):
            raise ValueError("Unknown resource probe source")
        if type(self.capabilities) is not frozenset:
            raise TypeError("Resource capabilities must be frozen")
        if not self.capabilities <= {
            "effective_cpu_capacity",
            "enforceable_memory_limit",
            "cgroup_memory_current",
            "process_rss",
            "process_cpu_time",
            "cgroup_memory_events",
            "cpu_pressure",
            "memory_pressure",
        }:
            raise ValueError("Unknown resource capability")
        fields = (
            ("effective_cpu_capacity", self.effective_cpu_capacity),
            ("enforceable_memory_limit", self.enforceable_memory_limit_bytes),
            ("cgroup_memory_current", self.cgroup_memory_current_bytes),
            ("process_rss", self.process_rss_bytes),
            ("process_cpu_time", self.cumulative_process_cpu_ns),
            ("cgroup_memory_events", self.cgroup_memory_events or None),
            ("cpu_pressure", self.cpu_pressure_avg10),
            ("memory_pressure", self.memory_pressure_avg10),
        )
        for capability, value in fields:
            if (capability in self.capabilities) != (value is not None):
                raise ValueError("Resource capability does not match available value")
        for value in (
            self.enforceable_memory_limit_bytes,
            self.cgroup_memory_current_bytes,
            self.process_rss_bytes,
            self.cumulative_process_cpu_ns,
        ):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Resource byte/time value must be nonnegative integer")
        for value in (
            self.effective_cpu_capacity,
            self.cpu_pressure_avg10,
            self.memory_pressure_avg10,
        ):
            if value is not None and (type(value) is not float or not (0 <= value < float("inf"))):
                raise ValueError("Resource capacity/pressure must be finite nonnegative float")
        if self.effective_cpu_capacity == 0:
            raise ValueError("Effective CPU capacity must be positive")
        keys = []
        for key, count in self.cgroup_memory_events:
            if type(key) is not str or not key or type(count) is not int or count < 0:
                raise ValueError("Cgroup event count is invalid")
            keys.append(key)
        if keys != sorted(set(keys)):
            raise ValueError("Cgroup event keys must be unique and canonical")


@dataclass(frozen=True, slots=True)
class RuntimeHealthSnapshot:
    captured_monotonic_ns: int
    probe: RuntimeResourceProbeSnapshot | None
    probe_stale: bool
    last_probe_failure: str | None
    completed_cycle_count: int
    recent_cycle_latencies_ns: tuple[int, ...]
    latency_p50_ns: int | None
    latency_p95_ns: int | None
    recent_engine_cpu_usage: float | None

    def __post_init__(self) -> None:
        if type(self.captured_monotonic_ns) is not int or self.captured_monotonic_ns < 0:
            raise ValueError("Runtime health capture needs monotonic time")
        if type(self.probe_stale) is not bool:
            raise TypeError("Probe stale flag must be boolean")
        if self.last_probe_failure is not None and (
            type(self.last_probe_failure) is not str or not self.last_probe_failure
        ):
            raise ValueError("Probe failure must be nonempty text")
        if type(self.completed_cycle_count) is not int or self.completed_cycle_count < 0:
            raise ValueError("Cycle sample count is invalid")
        if (
            type(self.recent_cycle_latencies_ns) is not tuple
            or len(self.recent_cycle_latencies_ns) != self.completed_cycle_count
            or len(self.recent_cycle_latencies_ns) > 128
            or any(type(value) is not int or value < 0 for value in self.recent_cycle_latencies_ns)
        ):
            raise ValueError("Recent cycle latency distribution is invalid")
        for value in (self.latency_p50_ns, self.latency_p95_ns):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Cycle latency percentile is invalid")
        if self.completed_cycle_count == 0 and (
            self.latency_p50_ns is not None
            or self.latency_p95_ns is not None
            or self.recent_engine_cpu_usage is not None
        ):
            raise ValueError("Empty cycle window has no aggregate")
        if self.recent_engine_cpu_usage is not None and (
            type(self.recent_engine_cpu_usage) is not float
            or not (0 <= self.recent_engine_cpu_usage < float("inf"))
        ):
            raise ValueError("Recent engine CPU usage must be finite and nonnegative")
