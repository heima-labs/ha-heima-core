"""O(1) cycle samples and slow-path resource snapshot aggregation."""

from collections import deque
from dataclasses import dataclass
from math import ceil

from ..contracts.runtime_resource_health import (
    RuntimeHealthSnapshot,
    RuntimeResourceProbeSnapshot,
)

_SAMPLE_CAPACITY = 128


@dataclass(frozen=True, slots=True)
class CycleResourceStart:
    monotonic_ns: int
    process_cpu_ns: int


@dataclass(frozen=True, slots=True)
class _CompletedCycleSample:
    start_ns: int
    end_ns: int
    cpu_delta_ns: int


class RuntimeResourceHealthOwner:
    """Record one sample per completed cycle; publish outside evaluation."""

    def __init__(self) -> None:
        self._samples: deque[_CompletedCycleSample] = deque(maxlen=_SAMPLE_CAPACITY)
        self._probe: RuntimeResourceProbeSnapshot | None = None
        self._last_probe_failure: str | None = None
        self._probe_stale = True
        self._active: CycleResourceStart | None = None
        self._last_published: RuntimeHealthSnapshot | None = None

    def begin_cycle(self, monotonic_ns: int, process_cpu_ns: int) -> CycleResourceStart:
        if self._active is not None:
            raise RuntimeError("A resource cycle sample is already active")
        if any(type(value) is not int or value < 0 for value in (monotonic_ns, process_cpu_ns)):
            raise ValueError("Resource sample clocks need nonnegative integer nanoseconds")
        self._active = CycleResourceStart(monotonic_ns, process_cpu_ns)
        return self._active

    def complete_cycle(
        self,
        start: CycleResourceStart,
        monotonic_ns: int,
        process_cpu_ns: int,
    ) -> None:
        if start is not self._active:
            raise RuntimeError("Resource cycle sample is not active")
        if (
            type(monotonic_ns) is not int
            or monotonic_ns < start.monotonic_ns
            or type(process_cpu_ns) is not int
            or process_cpu_ns < start.process_cpu_ns
        ):
            raise ValueError("Resource sample clocks moved backward")
        self._samples.append(
            _CompletedCycleSample(
                start.monotonic_ns,
                monotonic_ns,
                process_cpu_ns - start.process_cpu_ns,
            )
        )
        self._active = None

    def abort_cycle(self, start: CycleResourceStart) -> None:
        if start is not self._active:
            raise RuntimeError("Resource cycle sample is not active")
        self._active = None

    def accept_probe(self, probe: RuntimeResourceProbeSnapshot) -> None:
        if type(probe) is not RuntimeResourceProbeSnapshot:
            raise TypeError("Resource health needs a complete probe snapshot")
        probe.__post_init__()
        if (
            self._probe is not None
            and probe.captured_monotonic_ns < self._probe.captured_monotonic_ns
        ):
            raise ValueError("Resource probe cannot move backward")
        self._probe = probe
        self._probe_stale = False
        self._last_probe_failure = None

    def probe_failed(self, reason: str) -> None:
        if type(reason) is not str or not reason:
            raise ValueError("Probe failure needs a reason")
        self._probe_stale = True
        self._last_probe_failure = reason

    def publish(self, captured_monotonic_ns: int) -> RuntimeHealthSnapshot:
        """Sort bounded samples only on the slow publication path."""
        if type(captured_monotonic_ns) is not int or captured_monotonic_ns < 0:
            raise ValueError("Health publication needs monotonic time")
        if (
            self._last_published is not None
            and captured_monotonic_ns < self._last_published.captured_monotonic_ns
        ):
            raise ValueError("Health publication cannot move backward")
        samples = tuple(self._samples)
        sorted_latencies = sorted(sample.end_ns - sample.start_ns for sample in samples)
        count = len(samples)
        p50 = sorted_latencies[ceil(0.50 * count) - 1] if count else None
        p95 = sorted_latencies[ceil(0.95 * count) - 1] if count else None
        span = samples[-1].end_ns - samples[0].start_ns if samples else 0
        usage = float(sum(sample.cpu_delta_ns for sample in samples) / span) if span > 0 else None
        snapshot = RuntimeHealthSnapshot(
            captured_monotonic_ns,
            self._probe,
            self._probe_stale,
            self._last_probe_failure,
            count,
            tuple(sample.end_ns - sample.start_ns for sample in samples),
            p50,
            p95,
            usage,
        )
        self._last_published = snapshot
        return snapshot
