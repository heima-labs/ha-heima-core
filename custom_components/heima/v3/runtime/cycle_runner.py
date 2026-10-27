"""Synchronous Layer-0/1 cycle lease; no HA read or durability authority."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..contracts.calendar_views import CalendarViewRequirement
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.fact_state import FactIdentityKey
from ..contracts.house_facts import HouseFact
from .calendar_timeline import CalendarTimeline
from .clock import CycleTick
from .event_buffer import EventOccurrenceBuffer
from .frozen_calendar_view import FrozenCalendarView, freeze_calendar_view
from .frozen_history_capture import capture_frozen_history_view
from .frozen_history_view import FrozenHistoryView
from .history_view_requirement_staging import StagedHistoryViewRequirement
from .history_window_coverage import HistoryContinuityEvidence, certify_history_windows
from .previous_cycle import PreviousCycleOwner, PreviousCycleSnapshot
from .state_acceptance import (
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .state_buffer import StateTransitionBuffer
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
        self._history_view: FrozenHistoryView | None = None
        self._history_declarations: (
            tuple[tuple[str, tuple[StagedHistoryViewRequirement, ...]], ...] | None
        ) = None

    def begin(self, correlation_id: str) -> CycleLease:
        if self._active is not None:
            raise RuntimeError("A Layer-0/1 cycle is already open")
        tick = self._clock.next_cycle()
        self._finish_clock_gaps(tick)
        state = self._states.begin_cycle(
            tick.when, correlation_id, previous_when=tick.previous_when
        )
        lease = object.__new__(CycleLease)
        object.__setattr__(lease, "tick", tick)
        object.__setattr__(lease, "state", state)
        object.__setattr__(lease, "previous", self._previous.snapshot())
        self._active = lease
        self._history_view = None
        self._history_declarations = None
        return lease

    def _require_active(self, lease: CycleLease) -> None:
        if type(lease) is not CycleLease or self._active is not lease:
            raise RuntimeError("Cycle lease is no longer active")

    def capture_after_intake(self, lease: CycleLease) -> CycleInputBarrier:
        """Freeze the input boundary after an adapter-owned fresh intake."""
        self._require_active(lease)
        return self._states.capture_input_barrier(lease.state)

    def require_input_barrier(self, lease: CycleLease) -> CycleInputBarrier:
        """Return this active lease's already captured intake boundary."""
        self._require_active(lease)
        return self._states.require_input_barrier(lease.state)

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

    def frozen_history_view(
        self,
        lease: CycleLease,
        declarations: Mapping[str, tuple[StagedHistoryViewRequirement, ...]],
        read_continuity: Callable[[], HistoryContinuityEvidence],
        state_buffer: StateTransitionBuffer,
        event_buffer: EventOccurrenceBuffer,
    ) -> FrozenHistoryView:
        """Certify and pin one consumer-scoped hot-history view at this barrier.

        The owner supplies an exhaustive, trustworthy in-process continuity
        snapshot and serializes this call with buffer append/maintenance. This
        runner does not infer durable settlement from a captured barrier.
        """
        self._require_active(lease)
        barrier = self._states.require_input_barrier(lease.state)
        if not isinstance(declarations, Mapping) or not callable(read_continuity):
            raise TypeError("Frozen history needs declarations and a continuity reader")
        staged = dict(declarations)
        if any(type(consumer_id) is not str for consumer_id in staged):
            raise TypeError("Frozen history consumer ids must be text")
        if any(type(items) is not tuple for items in staged.values()):
            raise TypeError("Frozen history declarations must be immutable tuples")
        signature = tuple(sorted(staged.items()))
        cached = self._history_view
        if cached is not None:
            if signature != self._history_declarations:
                raise ValueError("Frozen history declarations changed after capture")
            return cached
        continuity = read_continuity()
        self._require_active(lease)
        if self._states.require_input_barrier(lease.state) is not barrier:
            raise RuntimeError("History barrier changed during continuity read")
        if dict(declarations) != staged:
            raise RuntimeError("History declarations changed during continuity read")
        evidence = certify_history_windows(
            barrier,
            staged,
            continuity,
            state_buffer=state_buffer,
            event_buffer=event_buffer,
        )
        view = capture_frozen_history_view(
            barrier,
            staged,
            evidence,
            state_buffer=state_buffer,
            event_buffer=event_buffer,
        )
        self._history_declarations = signature
        self._history_view = view
        return view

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
        self._history_view = None
        self._history_declarations = None
        return completed

    def abort(self, lease: CycleLease) -> None:
        """Discard an incomplete cycle without publishing a previous view."""
        self._require_active(lease)
        self._states.end_cycle(lease.state)
        self._active = None
        self._history_view = None
        self._history_declarations = None
