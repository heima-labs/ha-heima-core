"""Bind complete HA intake to one active cycle and its frozen history view."""

from collections.abc import Callable, Mapping

from .active_intake import collect_active_intake
from .cycle_runner import CycleLease, Layer01CycleRunner
from .event_buffer import EventOccurrenceBuffer
from .frozen_history_view import FrozenHistoryView
from .history_view_requirement_staging import (
    BufferStream,
    StagedHistoryViewRequirement,
)
from .in_process_continuity import InProcessContinuity
from .intake_evidence import CompleteIntakeEvidence
from .read_binding_inventory import StagedReadBindingInventory, StagedSensorRead
from .state_buffer import StateTransitionBuffer


def establish_first_cycle_intake(
    runner: Layer01CycleRunner,
    lease: CycleLease,
    continuity: InProcessContinuity,
    *,
    current_inventory: Callable[[], StagedReadBindingInventory],
    read_sensor: Callable[[StagedSensorRead], bool],
    source_health: Callable[[], bool],
) -> CompleteIntakeEvidence:
    """Capture the post-read barrier and anchor this process generation once.

    The trusted caller still owns actual HA freshness and gap reporting.
    """
    if type(runner) is not Layer01CycleRunner or type(lease) is not CycleLease:
        raise TypeError("Cycle intake needs one runner and lease")
    if type(continuity) is not InProcessContinuity:
        raise TypeError("Cycle intake needs its continuity owner")
    evidence = collect_active_intake(
        cycle_id=lease.state.cycle_id,
        capture_barrier=lambda: runner.capture_after_intake(lease),
        current_inventory=current_inventory,
        read_sensor=read_sensor,
        source_health=source_health,
    )
    continuity.establish_intake(evidence)
    return evidence


def freeze_cycle_history_after_intake(
    runner: Layer01CycleRunner,
    lease: CycleLease,
    evidence: CompleteIntakeEvidence,
    continuity: InProcessContinuity,
    declarations: Mapping[str, tuple[StagedHistoryViewRequirement, ...]],
    state_buffer: StateTransitionBuffer,
    event_buffer: EventOccurrenceBuffer,
) -> FrozenHistoryView:
    """Read exact current-cycle continuity only at the established intake barrier."""
    if type(runner) is not Layer01CycleRunner or type(lease) is not CycleLease:
        raise TypeError("History freeze needs one runner and lease")
    if type(evidence) is not CompleteIntakeEvidence or type(continuity) is not InProcessContinuity:
        raise TypeError("History freeze needs complete intake and continuity owner")
    if evidence.barrier.cycle_id != lease.state.cycle_id:
        raise ValueError("History intake needs the same cycle barrier")
    if runner.require_input_barrier(lease) is not evidence.barrier:
        raise ValueError("History intake needs the same cycle barrier")
    if not isinstance(declarations, Mapping):
        raise TypeError("History freeze needs staged declarations")
    streams: set[BufferStream] = set()
    for requirements in declarations.values():
        if type(requirements) is not tuple:
            raise TypeError("History freeze needs immutable declarations")
        for item in requirements:
            if type(item) is not StagedHistoryViewRequirement:
                raise TypeError("History freeze needs staged requirements")
            streams.add(item.requirement.stream)
    selected = tuple(sorted(streams, key=repr))
    return runner.frozen_history_view(
        lease,
        declarations,
        lambda: continuity.snapshot(evidence.barrier, selected),
        state_buffer,
        event_buffer,
    )
