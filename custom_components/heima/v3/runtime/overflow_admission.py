"""Pure bounded-overflow decision; applying it to a writer lease is separate."""

from dataclasses import dataclass

from ..contracts.instants import EvidenceInstant, parse_instant
from .pending_facts import PreparedPendingFact
from .queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
    LossStreamBinding,
    StreamQueueLoss,
    advance_global_invalidation,
    extend_global_loss,
    fact_queue_loss,
    merge_stream_losses,
    open_global_loss,
)
from .retry_queue_policy import RetryEvictionCandidate, retry_eviction_priority
from .state_acceptance import AppendOrder


@dataclass(frozen=True, slots=True)
class OverflowEntry:
    """Index metadata; byte_size must match the owner's prepared canonical bytes.

    loss_start is the earliest known affected instant declared by the boundary
    owner. For facts it is exactly when. No payload is copied into this index.
    """

    candidate: RetryEvictionCandidate
    when: EvidenceInstant
    byte_size: int
    stream_ref: str | None
    loss_start: EvidenceInstant

    def __post_init__(self) -> None:
        if type(self.candidate) is not RetryEvictionCandidate:
            raise TypeError("Overflow entry requires a queue candidate")
        parse_instant(self.when)
        parse_instant(self.loss_start)
        if self.loss_start > self.when:
            raise ValueError("A known loss cannot start after its queued boundary")
        if type(self.byte_size) is not int:
            raise TypeError("Overflow byte size must be an integer")
        if self.byte_size <= 0:
            raise ValueError("Overflow byte size must be positive")
        if self.candidate.kind == "boundary":
            if self.stream_ref is not None:
                raise ValueError("A process boundary has no fact stream reference")
        else:
            if type(self.stream_ref) is not str:
                raise TypeError("A fact entry requires a primitive stream reference")
            if self.loss_start != self.when:
                raise ValueError("A fact loss uses its actual acceptance instant")
            # Also validates a complete marker's reference size at this boundary.
            StreamQueueLoss(self.stream_ref, self.when, self.when)


def overflow_fact_entry(binding: LossStreamBinding, item: PreparedPendingFact) -> OverflowEntry:
    loss = fact_queue_loss(binding, item)
    return OverflowEntry(
        item.candidate, item.fact.when, item.byte_size, loss.stream_ref, item.fact.when
    )


@dataclass(frozen=True, slots=True)
class OverflowAdmissionPlan:
    """Order refs and loss values, not permission to mutate an in-flight batch."""

    retained: tuple[AppendOrder, ...]
    discarded: tuple[AppendOrder, ...]
    stream_losses: tuple[StreamQueueLoss, ...]
    global_loss: GlobalQueueLoss | None
    payload_bytes: int
    stream_loss_bytes: int

    @property
    def queued_bytes(self) -> int:
        global_bytes = (
            0 if self.global_loss is None else len(self.global_loss.projection().canonical_bytes)
        )
        return self.payload_bytes + self.stream_loss_bytes + global_bytes

    @property
    def accounted_bytes(self) -> int:
        # Actual global marker bytes consume this reserve, never a double charge.
        return self.payload_bytes + self.stream_loss_bytes + GLOBAL_LOSS_RESERVE_BYTES


class _LossAccounting:
    """One calculation's local loss accumulator; never retained by the live queue."""

    def __init__(
        self, streams: tuple[StreamQueueLoss, ...], global_loss: GlobalQueueLoss | None
    ) -> None:
        if type(streams) is not tuple:
            raise TypeError("Loss snapshot must be immutable")
        if global_loss is not None:
            if type(global_loss) is not GlobalQueueLoss:
                raise TypeError("Global loss snapshot requires GlobalQueueLoss")
        if global_loss is not None and streams:
            raise ValueError("A global epoch replaces pending stream loss markers")
        self.global_loss = global_loss
        self.streams: dict[str, StreamQueueLoss] = {}
        self.byte_size = 0
        for marker in streams:
            if type(marker) is not StreamQueueLoss:
                raise TypeError("Stream loss snapshot requires stream markers")
            if marker.stream_ref in self.streams:
                raise ValueError("Stream loss snapshot repeats a reference")
            self.streams[marker.stream_ref] = marker
            self.byte_size += len(marker.projection().canonical_bytes)

    def ordinary(self, entry: OverflowEntry) -> None:
        if self.global_loss is not None:
            self.global_loss = extend_global_loss(self.global_loss, entry.loss_start, entry.when)
            return
        assert entry.stream_ref is not None  # Only state/event tiers call this.
        marker = StreamQueueLoss(entry.stream_ref, entry.loss_start, entry.when)
        previous = self.streams.get(entry.stream_ref)
        if previous is not None:
            self.byte_size -= len(previous.projection().canonical_bytes)
            marker = merge_stream_losses(previous, marker)
        self.streams[entry.stream_ref] = marker
        self.byte_size += len(marker.projection().canonical_bytes)

    def irreducible(
        self, first: EvidenceInstant, last: EvidenceInstant, detection: OverflowEntry
    ) -> None:
        if self.global_loss is None:
            self.global_loss = open_global_loss(
                first,
                last,
                detection.when,
                detection.candidate.order,
                replaced_losses=tuple(self.streams.values()),
            )
        else:
            extended = extend_global_loss(self.global_loss, first, last)
            self.global_loss = advance_global_invalidation(
                extended, detection.when, detection.candidate.order
            )
        self.streams.clear()
        self.byte_size = 0


def _validate_entries(entries: tuple[OverflowEntry, ...]) -> None:
    previous: OverflowEntry | None = None
    for entry in entries:
        if type(entry) is not OverflowEntry:
            raise TypeError("Overflow decision requires concrete entries")
        if previous is not None:
            before, order = previous.candidate.order, entry.candidate.order
            if (order.cycle_id, order.ordinal) <= (before.cycle_id, before.ordinal):
                raise ValueError("Overflow entries must be in strict append order")
            if order.cycle_id == before.cycle_id:
                if entry.when != previous.when:
                    raise ValueError("One cycle must have one instant")
            elif entry.when <= previous.when:
                raise ValueError("A later cycle needs a later instant")
        previous = entry


def plan_overflow_admission(
    pending: tuple[OverflowEntry, ...],
    incoming: OverflowEntry,
    *,
    capacity_bytes: int,
    stream_losses: tuple[StreamQueueLoss, ...] = (),
    global_loss: GlobalQueueLoss | None = None,
) -> OverflowAdmissionPlan:
    """Decide ordinary/global loss with exact metadata growth and one reserve.

    Only call at pressure (ordinary append has an O(1) capacity check). Inputs
    describe a coherent staged index snapshot. This pure O(n) result carries no
    source authority, writer receipt, queue mutation, recovery or closure proof.
    """
    if type(capacity_bytes) is not int:
        raise TypeError("Overflow capacity must be integer bytes")
    if capacity_bytes < GLOBAL_LOSS_RESERVE_BYTES:
        raise ValueError("Overflow capacity cannot contain the fixed global reserve")
    if type(pending) is not tuple:
        raise TypeError("Pending overflow snapshot must be immutable")
    _validate_entries((*pending, incoming))
    losses = _LossAccounting(stream_losses, global_loss)
    for marker in stream_losses:
        if marker.last_lost_at > incoming.when:
            raise ValueError("Pending loss cannot be from a future cycle")
    if global_loss is not None:
        if global_loss.last_lost_at > incoming.when:
            raise ValueError("Global loss cannot be from a future cycle")
        # Validate the supplied coordinator boundary without adopting this new
        # invalidation unless an irreducible loss actually occurs below.
        advance_global_invalidation(global_loss, incoming.when, incoming.candidate.order)
    remaining = {entry.candidate.order: entry for entry in pending}
    payload_bytes = sum(entry.byte_size for entry in pending)
    discarded: list[AppendOrder] = []
    if incoming.byte_size > capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES:
        discarded.append(incoming.candidate.order)
        if incoming.candidate.kind == "event":
            losses.ordinary(incoming)
        else:
            losses.irreducible(incoming.loss_start, incoming.when, incoming)
    else:
        remaining[incoming.candidate.order] = incoming
        payload_bytes += incoming.byte_size
    priority = retry_eviction_priority(tuple(entry.candidate for entry in remaining.values()))
    for tier in (priority.superseded_states, priority.events):
        for order in tier:
            if payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES <= capacity_bytes:
                break
            entry = remaining.pop(order)
            payload_bytes -= entry.byte_size
            discarded.append(order)
            losses.ordinary(entry)
    if payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
        if losses.global_loss is None:
            if losses.streams:
                first_marker = next(iter(losses.streams.values()))
                losses.irreducible(first_marker.first_lost_at, first_marker.last_lost_at, incoming)
    while payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
        # Ordinary tiers are exhausted; every remaining item is now protected.
        order = next(iter(remaining))
        entry = remaining.pop(order)
        payload_bytes -= entry.byte_size
        discarded.append(order)
        losses.irreducible(entry.loss_start, entry.when, incoming)
    return OverflowAdmissionPlan(
        tuple(remaining),
        tuple(discarded),
        tuple(losses.streams[ref] for ref in sorted(losses.streams)),
        losses.global_loss,
        payload_bytes,
        losses.byte_size,
    )
