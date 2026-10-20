"""Canonical queued cycle boundary, distinct from durable cycle completion."""

from dataclasses import dataclass

from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.instants import EvidenceInstant
from .retry_queue_policy import RetryEvictionCandidate
from .state_acceptance import AppendOrder, CompletedCycleBoundary


@dataclass(frozen=True, slots=True, init=False)
class PreparedPendingCycleMarker:
    marker: CycleCommitMarker
    candidate: RetryEvictionCandidate
    loss_start: EvidenceInstant
    encoded: bytes

    def __init__(self) -> None:
        raise TypeError("Use prepare_pending_cycle_marker after completing a cycle")

    @property
    def byte_size(self) -> int:
        return len(self.encoded)


def prepare_pending_cycle_marker(
    completed: CompletedCycleBoundary, marker: CycleCommitMarker
) -> PreparedPendingCycleMarker:
    """Place the marker immediately after its completed allocator boundary.

    The extra ordinal is an internal queue position, never an accepted fact or
    a claim that the coordinator allocated another fact append position.
    """
    if type(completed) is not CompletedCycleBoundary:
        raise TypeError("Queue cycle marker requires a completed allocator boundary")
    if type(marker) is not CycleCommitMarker:
        raise TypeError("Queue cycle marker requires a concrete marker")
    CycleCommitMarker.__post_init__(marker)
    if marker.cycle_id != completed.input_barrier.cycle_id:
        raise ValueError("Queue marker belongs to another cycle")
    if marker.completed_at < completed.input_barrier.when:
        raise ValueError("Queue marker cannot precede its cycle intake")
    prepared = object.__new__(PreparedPendingCycleMarker)
    object.__setattr__(prepared, "marker", marker)
    object.__setattr__(
        prepared,
        "candidate",
        RetryEvictionCandidate(
            AppendOrder(marker.cycle_id, completed.max_append_ordinal + 1), "boundary"
        ),
    )
    object.__setattr__(prepared, "loss_start", completed.input_barrier.when)
    object.__setattr__(prepared, "encoded", marker.projection().canonical_bytes)
    return prepared
