"""Process-clock boundary for one meaningful engine evaluation and commit."""

import time
from collections.abc import Callable

from ...runtime.resource_health import CycleResourceStart, RuntimeResourceHealthOwner


class HACycleResourceTiming:
    """Mark first meaningful intake and completed result commit once per cycle."""

    def __init__(
        self,
        owner: RuntimeResourceHealthOwner,
        *,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
        process_cpu_ns: Callable[[], int] = time.process_time_ns,
    ) -> None:
        if type(owner) is not RuntimeResourceHealthOwner:
            raise TypeError("Cycle timing needs its resource health owner")
        if not callable(monotonic_ns) or not callable(process_cpu_ns):
            raise TypeError("Cycle timing needs both process clocks")
        self._owner = owner
        self._monotonic_ns = monotonic_ns
        self._process_cpu_ns = process_cpu_ns
        self._cycle_id: int | None = None
        self._start: CycleResourceStart | None = None

    def open_cycle(self, cycle_id: int) -> None:
        if type(cycle_id) is not int or cycle_id < 0:
            raise ValueError("Cycle timing needs a nonnegative cycle id")
        if self._cycle_id is not None:
            raise RuntimeError("A resource-timed cycle is already open")
        self._cycle_id = cycle_id

    def accepted_meaningful_event(self, cycle_id: int) -> None:
        if self._cycle_id != cycle_id:
            raise RuntimeError("Resource timing cycle is not current")
        if self._start is None:
            self._start = self._owner.begin_cycle(self._monotonic_ns(), self._process_cpu_ns())

    def complete_after_result_commit(self, cycle_id: int) -> None:
        if self._cycle_id != cycle_id:
            raise RuntimeError("Resource timing cycle is not current")
        if self._start is not None:
            self._owner.complete_cycle(self._start, self._monotonic_ns(), self._process_cpu_ns())
        self._start = None
        self._cycle_id = None

    def abort_cycle(self, cycle_id: int) -> None:
        if self._cycle_id != cycle_id:
            raise RuntimeError("Resource timing cycle is not current")
        if self._start is not None:
            self._owner.abort_cycle(self._start)
        self._start = None
        self._cycle_id = None
