"""Synchronous Layer-0/1 cycle lease; no HA read or durability authority."""

from collections.abc import Callable
from dataclasses import dataclass

from ..contracts.calendar_views import CalendarViewRequirement
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.fact_state import FactIdentityKey
from ..contracts.house_facts import HouseFact
from .calendar_timeline import CalendarTimeline
from .clock import CycleTick
from .frozen_calendar_view import FrozenCalendarView, freeze_calendar_view
from .previous_cycle import PreviousCycleOwner, PreviousCycleSnapshot
from .state_acceptance import (
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .timing_clock import TimingClock


@dataclass(frozen=True, slots=True, init=False)
class CycleLease:
    """One instant and one pinned state generation with a frozen prior view."""

    tick: CycleTick
    state: StateCycleContext
    previous: PreviousCycleSnapshot

    def __init__(self) -> None:
        raise TypeError("Open a cycle through its runner")


class Layer01CycleRunner:
    """Order clock, state admission, intake barrier and previous-cycle seal.

    The evaluator owns fresh intake, all producers, forwarding, and durable
    settlement. A returned boundary is only a completed allocator position,
    never proof of intake, durability or historical coverage. No await or I/O
    occurs while a lease is active.
    """

    def __init__(
        self,
        clock: TimingClock,
        states: StateAcceptanceCoordinator,
        previous: PreviousCycleOwner,
        finish_clock_gaps: Callable[[CycleTick], None],
    ) -> None:
        if type(clock) is not TimingClock:
            raise TypeError("Cycle runner requires its timing clock")
        if type(states) is not StateAcceptanceCoordinator:
            raise TypeError("Cycle runner requires state admission")
        if type(previous) is not PreviousCycleOwner:
            raise TypeError("Cycle runner requires a previous-cycle owner")
        if not callable(finish_clock_gaps):
            raise TypeError("Cycle runner requires a clock-gap completion port")
        self._clock = clock
        self._states = states
        self._previous = previous
        self._finish_clock_gaps = finish_clock_gaps
        self._active: CycleLease | None = None

    def begin(self, correlation_id: str) -> CycleLease:
        if self._active is not None:
            raise RuntimeError("A Layer-0/1 cycle is already open")
        tick = self._clock.next_cycle()
        self._finish_clock_gaps(tick)
        state = self._states.begin_cycle(tick.when, correlation_id)
        lease = object.__new__(CycleLease)
        object.__setattr__(lease, "tick", tick)
        object.__setattr__(lease, "state", state)
        object.__setattr__(lease, "previous", self._previous.snapshot())
        self._active = lease
        return lease

    def _require_active(self, lease: CycleLease) -> None:
        if type(lease) is not CycleLease or self._active is not lease:
            raise RuntimeError("Cycle lease is no longer active")

    def capture_after_intake(self, lease: CycleLease) -> CycleInputBarrier:
        """Freeze the input boundary after an adapter-owned fresh intake."""
        self._require_active(lease)
        return self._states.capture_input_barrier(lease.state)

    def final_state_facts(
        self, lease: CycleLease
    ) -> tuple[tuple[FactIdentityKey, HouseFact | None], ...]:
        """Read the exact declared prior-memory keys from the current state index."""
        self._require_active(lease)
        return tuple(
            (key, current.fact if (current := self._states.current(key)) is not None else None)
            for key in lease.previous.declared
        )

    def frozen_calendar_view(
        self,
        lease: CycleLease,
        requirements: tuple[CalendarViewRequirement, ...],
        timeline: CalendarTimeline,
    ) -> FrozenCalendarView:
        """Freeze staged calendar reads only after this lease's intake barrier."""
        self._require_active(lease)
        barrier = self._states.require_input_barrier(lease.state)
        return freeze_calendar_view(barrier, requirements, timeline)

    def complete(
        self,
        lease: CycleLease,
        final_facts: tuple[tuple[FactIdentityKey, HouseFact | None], ...],
    ) -> CompletedCycleBoundary:
        """Publish the previous-cycle view only after state completion succeeds."""
        self._require_active(lease)
        if self._previous.snapshot().records is not lease.previous.records:
            raise RuntimeError("Previous-cycle declarations changed during the cycle")
        self._previous.validate_seal(lease.state.cycle_id, lease.tick.when, final_facts)
        completed = self._states.complete_cycle(lease.state)
        self._previous.seal(lease.state.cycle_id, lease.tick.when, final_facts)
        self._active = None
        return completed

    def abort(self, lease: CycleLease) -> None:
        """Discard an incomplete cycle without publishing a previous view."""
        self._require_active(lease)
        self._states.end_cycle(lease.state)
        self._active = None
