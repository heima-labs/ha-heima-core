"""Bounded standard-library resource probe, run outside the engine cycle."""

import asyncio
import os
import time
from collections.abc import Callable
from pathlib import Path

from ...contracts.runtime_resource_health import (
    ProbeSource,
    ResourceCapability,
    RuntimeResourceProbeSnapshot,
)
from ...runtime.resource_health import RuntimeResourceHealthOwner
from ...runtime.resource_health_publication import RuntimeResourceHealthPublisher

_READ_LIMIT = 4096


def _read(path: Path) -> str | None:
    try:
        with path.open("r", encoding="ascii") as stream:
            value = stream.read(_READ_LIMIT + 1)
    except FileNotFoundError, PermissionError:
        return None
    if len(value) > _READ_LIMIT:
        raise ValueError("Resource probe file exceeds bounded read")
    return value.strip()


def _nonnegative_integer(value: str | None) -> int | None:
    if value is None or not value.isascii() or not value.isdecimal():
        return None
    result = int(value)
    return result if result >= 0 else None


def _cpuset_count(value: str | None) -> int | None:
    if value is None or not value:
        return None
    intervals = []
    for part in value.split(","):
        pieces = part.split("-")
        if len(pieces) not in (1, 2):
            return None
        lower = _nonnegative_integer(pieces[0])
        upper = _nonnegative_integer(pieces[-1])
        if lower is None or upper is None or upper < lower:
            return None
        intervals.append((lower, upper))
    intervals.sort()
    if any(next_lower <= upper for (_, upper), (next_lower, _) in zip(intervals, intervals[1:])):
        return None
    return sum(upper - lower + 1 for lower, upper in intervals)


def _cpu_quota(value: str | None) -> float | None:
    if value is None:
        return None
    pieces = value.split()
    if len(pieces) != 2 or pieces[0] == "max":
        return None
    quota = _nonnegative_integer(pieces[0])
    period = _nonnegative_integer(pieces[1])
    if quota is None or period is None or quota == 0 or period == 0:
        return None
    result = quota / period
    return float(result) if 0 < result < float("inf") else None


def _memory_events(value: str | None) -> tuple[tuple[str, int], ...]:
    if value is None:
        return ()
    events = []
    for line in value.splitlines():
        pieces = line.split()
        if len(pieces) != 2 or not pieces[0]:
            return ()
        count = _nonnegative_integer(pieces[1])
        if count is None:
            return ()
        events.append((pieces[0], count))
    keys = [key for key, _ in events]
    return tuple(sorted(events)) if len(keys) == len(set(keys)) else ()


def _pressure_avg10(value: str | None) -> float | None:
    if value is None:
        return None
    for line in value.splitlines():
        pieces = line.split()
        if not pieces or pieces[0] != "some":
            continue
        for piece in pieces[1:]:
            if piece.startswith("avg10="):
                try:
                    result = float(piece[6:])
                except ValueError:
                    return None
                return result if 0 <= result < float("inf") else None
    return None


def _cgroup_directories(cgroup_root: Path, process_root: Path) -> tuple[Path, ...]:
    """Resolve a cgroup v2 process path within the mounted subtree."""
    membership = _read(process_root / "cgroup")
    if membership is None:
        return (cgroup_root,)
    for line in membership.splitlines():
        if not line.startswith("0::/"):
            continue
        relative = line[4:]
        if not relative:
            return (cgroup_root,)
        parts = relative.split("/")
        if any(part in ("", ".", "..") for part in parts):
            return (cgroup_root,)
        candidate = cgroup_root.joinpath(*parts)
        if not candidate.is_dir():
            return (cgroup_root,)
        directories = [candidate]
        while directories[-1] != cgroup_root:
            directories.append(directories[-1].parent)
        return tuple(directories)
    return (cgroup_root,)


def probe_runtime_resources(
    *,
    cgroup_root: Path = Path("/sys/fs/cgroup"),
    process_root: Path = Path("/proc/self"),
    monotonic_ns: int | None = None,
    process_cpu_ns: int | None = None,
    affinity_count: int | None = None,
    page_size: int | None = None,
) -> RuntimeResourceProbeSnapshot:
    """Read only available enforceable limits; never infer whole-host allocation."""
    when = time.monotonic_ns() if monotonic_ns is None else monotonic_ns
    cpu_time = time.process_time_ns() if process_cpu_ns is None else process_cpu_ns
    if type(when) is not int or when < 0 or type(cpu_time) is not int or cpu_time < 0:
        raise ValueError("Resource probe clocks must be nonnegative integer nanoseconds")
    if affinity_count is None and hasattr(os, "sched_getaffinity"):
        try:
            affinity_count = len(os.sched_getaffinity(0))
        except OSError:
            pass
    if affinity_count is not None and (type(affinity_count) is not int or affinity_count < 1):
        raise ValueError("Resource affinity count must be positive")
    if page_size is None:
        try:
            page_size = os.sysconf("SC_PAGE_SIZE")
        except AttributeError, ValueError, OSError:
            pass
    if page_size is not None and (type(page_size) is not int or page_size < 1):
        raise ValueError("Resource page size must be positive")
    cgroup = (cgroup_root / "cgroup.controllers").exists()
    directories = _cgroup_directories(cgroup_root, process_root) if cgroup else ()
    leaf = directories[0] if directories else cgroup_root
    source: ProbeSource = "linux_cgroup_v2" if cgroup else "portable"
    capabilities: set[ResourceCapability] = {"process_cpu_time"}
    candidates: list[float] = []
    if affinity_count is not None:
        candidates.append(float(affinity_count))
    if cgroup:
        for directory in directories:
            quota = _cpu_quota(_read(directory / "cpu.max"))
            if quota is not None:
                candidates.append(quota)
        cpuset = _cpuset_count(_read(leaf / "cpuset.cpus.effective"))
        if cpuset is not None:
            candidates.append(float(cpuset))
    effective_cpu = min(candidates) if candidates else None
    if effective_cpu is not None:
        capabilities.add("effective_cpu_capacity")
    memory_limit = None
    memory_current = None
    events: tuple[tuple[str, int], ...] = ()
    cpu_pressure = None
    memory_pressure = None
    if cgroup:
        limits = [
            limit
            for directory in directories
            if (limit := _nonnegative_integer(_read(directory / "memory.max"))) is not None
            and limit > 0
        ]
        memory_limit = min(limits) if limits else None
        memory_current = _nonnegative_integer(_read(leaf / "memory.current"))
        events = _memory_events(_read(leaf / "memory.events"))
        cpu_pressure = _pressure_avg10(_read(leaf / "cpu.pressure"))
        memory_pressure = _pressure_avg10(_read(leaf / "memory.pressure"))
    available_fields: tuple[tuple[ResourceCapability, object | None], ...] = (
        ("enforceable_memory_limit", memory_limit),
        ("cgroup_memory_current", memory_current),
        ("cgroup_memory_events", events or None),
        ("cpu_pressure", cpu_pressure),
        ("memory_pressure", memory_pressure),
    )
    for capability, value in available_fields:
        if value is not None:
            capabilities.add(capability)
    rss = None
    statm = _read(process_root / "statm")
    if statm is not None and page_size is not None:
        pieces = statm.split()
        if len(pieces) >= 2:
            pages = _nonnegative_integer(pieces[1])
            if pages is not None:
                rss = pages * page_size
                capabilities.add("process_rss")
    return RuntimeResourceProbeSnapshot(
        when,
        source,
        frozenset(capabilities),
        effective_cpu,
        memory_limit,
        memory_current,
        rss,
        cpu_time,
        events,
        cpu_pressure,
        memory_pressure,
    )


async def refresh_resource_health(
    owner: RuntimeResourceHealthOwner,
    *,
    cgroup_root: Path = Path("/sys/fs/cgroup"),
    process_root: Path = Path("/proc/self"),
    probe: Callable[..., RuntimeResourceProbeSnapshot] | None = None,
) -> None:
    """Run the probe off-loop and retain the prior complete reading on failure."""
    try:
        probe_fn = probe_runtime_resources if probe is None else probe
        reading = await asyncio.to_thread(
            probe_fn,
            cgroup_root=cgroup_root,
            process_root=process_root,
        )
        owner.accept_probe(reading)
    except Exception as error:  # noqa: BLE001 - every probe failure is contained
        owner.probe_failed(type(error).__qualname__)


class HAResourceHealthRefresh:
    """One bootstrap refresh and one attempt per continuity-clock tick."""

    def __init__(
        self,
        owner: RuntimeResourceHealthOwner,
        publisher: RuntimeResourceHealthPublisher,
        *,
        probe: Callable[..., RuntimeResourceProbeSnapshot] | None = None,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self._owner = owner
        self._publisher = publisher
        self._probe = probe
        self._monotonic_ns = monotonic_ns
        self._task: asyncio.Task[None] | None = None

    async def bootstrap(self) -> None:
        await self._refresh()

    def on_tick(self) -> None:
        if self._task is not None:
            if not self._task.done():
                self._owner.probe_failed("refresh_in_flight")
                self._publisher.publish(self._monotonic_ns())
                return
        self._task = asyncio.create_task(self._refresh())

    async def _refresh(self) -> None:
        await refresh_resource_health(self._owner, probe=self._probe)
        self._publisher.publish(self._monotonic_ns())

    async def aclose(self) -> None:
        if self._task is None:
            return
        if self._task.done():
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
