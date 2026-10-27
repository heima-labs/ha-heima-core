"""Pure bounded-overflow decision; applying it to a writer lease is separate."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from ..contracts.instants import EvidenceInstant, parse_instant
from .pending_cycle_marker import PreparedPendingCycleMarker
from .pending_facts import PreparedPendingFact
from .queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
    LossStreamBinding,
    StreamQueueLoss,
    advance_global_invalidation,
    fact_queue_loss,
)
from .retry_queue_policy import RetryEvictionCandidate, retry_eviction_priority
from .state_acceptance import AppendOrder


@dataclass(frozen=True, slots=True)
class OverflowEntry:
    """Index metadata; byte_size must match the owner's prepared canonical bytes.

    `when` orders cycles and dates invalidation; a boundary's loss may extend
    through its later completion instant. For facts both instants coincide.
    No payload is copied into this index.
    """

    candidate: RetryEvictionCandidate
    when: EvidenceInstant
    byte_size: int
    stream_ref: str | None
    loss_start: EvidenceInstant
    loss_end: EvidenceInstant | None = None

    @property
    def loss_through(self) -> EvidenceInstant:
        return self.when if self.loss_end is None else self.loss_end

    def __post_init__(self) -> None:
        if type(self.candidate) is not RetryEvictionCandidate:
            raise TypeError("Overflow entry requires a queue candidate")
        parse_instant(self.when)
        parse_instant(self.loss_start)
        if self.loss_end is not None:
            parse_instant(self.loss_end)
        if self.loss_start > self.when:
            raise ValueError("A known loss cannot start after its queued boundary")
        if self.loss_through < self.when:
            raise ValueError("A boundary loss cannot end before its cycle instant")
        if type(self.byte_size) is not int:
            raise TypeError("Overflow byte size must be an integer")
        if self.byte_size <= 0:
            raise ValueError("Overflow byte size must be positive")
        if self.candidate.kind == "boundary":
            if self.stream_ref is not None:
                raise ValueError("A process boundary has no fact stream reference")
        else:
            if self.loss_end is not None:
                raise ValueError("A fact loss cannot have a separate completion instant")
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


def overflow_cycle_marker_entry(item: PreparedPendingCycleMarker) -> OverflowEntry:
    """Use the real canonical marker bytes and earliest uncertain cycle instant."""
    if type(item) is not PreparedPendingCycleMarker:
        raise TypeError("Overflow boundary requires a prepared cycle marker")
    return OverflowEntry(
        item.candidate,
        item.loss_start,
        item.byte_size,
        None,
        item.loss_start,
        item.marker.completed_at,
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


def _staged_fact_entry(binding: LossStreamBinding, item: PreparedPendingFact) -> OverflowEntry:
    """Internal trusted-owner view, after binding lookup and prepared admission.

    PreparedPendingFact has already validated order/time/kind. Installed bindings
    prove the complete marker reference fits, and lookup proves stream identity.
    Do not serialize a hypothetical loss for a record that may remain queued.
    """
    entry = object.__new__(OverflowEntry)
    object.__setattr__(entry, "candidate", item.candidate)
    object.__setattr__(entry, "when", item.fact.when)
    object.__setattr__(entry, "byte_size", item.byte_size)
    object.__setattr__(entry, "stream_ref", binding.stream_ref)
    object.__setattr__(entry, "loss_start", item.fact.when)
    object.__setattr__(entry, "loss_end", None)
    return entry


class _LossAccounting:
    """Local range overlay; serialize final changed markers once per decision.

    Canonical EvidenceInstant strings have fixed byte width, so extending a range
    cannot change an existing stream marker's size. Only a newly affected stream
    needs sizing. No mutation of the owner's published marker objects occurs.
    """

    def __init__(
        self,
        streams: Mapping[str, StreamQueueLoss],
        stream_bytes: int,
        global_loss: GlobalQueueLoss | None,
    ) -> None:
        self.original = streams
        self.updates: dict[str, tuple[EvidenceInstant, EvidenceInstant]] = {}
        self.byte_size = stream_bytes
        self.replace_streams = False
        self.global_loss = global_loss
        self.has_global = global_loss is not None
        self.global_changed = False
        self.first = None if global_loss is None else global_loss.first_lost_at
        self.last = None if global_loss is None else global_loss.last_lost_at
        self.invalidation = None if global_loss is None else global_loss.invalidated_at
        self.order = None if global_loss is None else global_loss.invalidation_order

    def ordinary(self, entry: OverflowEntry) -> None:
        if self.has_global:
            assert self.first is not None and self.last is not None
            self.first = min(self.first, entry.loss_start)
            self.last = max(self.last, entry.loss_through)
            self.global_changed = True
            return
        assert entry.stream_ref is not None
        previous = self.updates.get(entry.stream_ref)
        if previous is None:
            original = self.original.get(entry.stream_ref)
            if original is None:
                marker = StreamQueueLoss(entry.stream_ref, entry.loss_start, entry.loss_through)
                self.byte_size += len(marker.projection().canonical_bytes)
                previous = (entry.loss_start, entry.loss_through)
            else:
                previous = (original.first_lost_at, original.last_lost_at)
        self.updates[entry.stream_ref] = (
            min(previous[0], entry.loss_start),
            max(previous[1], entry.loss_through),
        )

    def irreducible(
        self, first: EvidenceInstant, last: EvidenceInstant, detection: OverflowEntry
    ) -> None:
        if self.has_global:
            assert self.first is not None and self.last is not None
            first, last = min(first, self.first), max(last, self.last)
        else:
            for marker in self.original.values():
                first = min(first, marker.first_lost_at)
                last = max(last, marker.last_lost_at)
            for bounds in self.updates.values():
                first, last = min(first, bounds[0]), max(last, bounds[1])
        self.first, self.last = first, last
        self.invalidation, self.order = detection.when, detection.candidate.order
        self.has_global = True
        self.global_changed = True
        self.updates.clear()
        self.replace_streams = True
        self.byte_size = 0

    def finish_global(self) -> GlobalQueueLoss | None:
        if not self.global_changed:
            return self.global_loss
        assert self.first is not None and self.last is not None
        assert self.invalidation is not None and self.order is not None
        return GlobalQueueLoss(self.first, self.last, self.invalidation, self.order)

    def finish_streams(self) -> tuple[StreamQueueLoss, ...]:
        return tuple(
            StreamQueueLoss(ref, first, last) for ref, (first, last) in self.updates.items()
        )


@dataclass(frozen=True, slots=True)
class OverflowAdmissionDelta:
    """Trusted serialized-owner result: changed refs/markers, never all survivors."""

    retained_incoming: bool
    discarded: tuple[AppendOrder, ...]
    stream_updates: tuple[StreamQueueLoss, ...]
    replace_streams: bool
    global_loss: GlobalQueueLoss | None
    payload_bytes: int
    stream_loss_bytes: int


def plan_indexed_overflow(
    incoming: OverflowEntry,
    *,
    payload_bytes: int,
    capacity_bytes: int,
    stream_losses: Mapping[str, StreamQueueLoss],
    stream_loss_bytes: int,
    global_loss: GlobalQueueLoss | None,
    superseded_states: Iterable[OverflowEntry],
    events: Iterable[OverflowEntry],
    all_entries: Iterable[OverflowEntry],
) -> OverflowAdmissionDelta:
    """Shared overflow policy over lazy, validated indexes owned by the caller.

    Priority iterators include eligible non-oversized input; all_entries needs
    only older pending records (a non-oversized input fits alone). All indexes
    must stay stable until this synchronous decision returns. Unlike
    the public snapshot wrapper, this internal owner interface does not rescan
    staged bindings, all pending metadata or all existing loss markers.
    """
    losses = _LossAccounting(stream_losses, stream_loss_bytes, global_loss)
    if global_loss is not None:
        advance_global_invalidation(global_loss, incoming.when, incoming.candidate.order)
    oversized = incoming.byte_size > capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES
    discarded: list[AppendOrder] = []
    if oversized:
        discarded.append(incoming.candidate.order)
        if incoming.candidate.kind == "event":
            losses.ordinary(incoming)
        else:
            losses.irreducible(incoming.loss_start, incoming.loss_through, incoming)
    else:
        payload_bytes += incoming.byte_size
    for tier in (superseded_states, events):
        candidates = iter(tier)
        while payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
            entry = next(candidates, None)
            if entry is None:
                break
            payload_bytes -= entry.byte_size
            discarded.append(entry.candidate.order)
            losses.ordinary(entry)
    if payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
        if not losses.has_global:
            if losses.original or losses.updates:
                bounds = next(iter(losses.updates.values()), None)
                if bounds is None:
                    seed = next(iter(losses.original.values()))
                    bounds = (seed.first_lost_at, seed.last_lost_at)
                losses.irreducible(bounds[0], bounds[1], incoming)
    if payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
        removed = set(discarded)
        candidates = iter(all_entries)
        while payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:
            entry = next(candidates)
            if entry.candidate.order in removed:
                continue
            payload_bytes -= entry.byte_size
            discarded.append(entry.candidate.order)
            losses.irreducible(entry.loss_start, entry.loss_through, incoming)
    return OverflowAdmissionDelta(
        incoming.candidate.order not in discarded,
        tuple(discarded),
        losses.finish_streams(),
        losses.replace_streams,
        losses.finish_global(),
        payload_bytes,
        losses.byte_size,
    )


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
                if entry.when < previous.when:
                    raise ValueError("One cycle's entry instants cannot regress")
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
    if type(stream_losses) is not tuple:
        raise TypeError("Loss snapshot must be immutable")
    if global_loss is not None:
        if type(global_loss) is not GlobalQueueLoss:
            raise TypeError("Global loss snapshot requires GlobalQueueLoss")
        if stream_losses:
            raise ValueError("A global epoch replaces pending stream loss markers")
        if global_loss.last_lost_at > incoming.when:
            raise ValueError("Global loss cannot be from a future cycle")
    streams: dict[str, StreamQueueLoss] = {}
    for marker in stream_losses:
        if type(marker) is not StreamQueueLoss:
            raise TypeError("Stream loss snapshot requires stream markers")
        if marker.stream_ref in streams:
            raise ValueError("Stream loss snapshot repeats a reference")
        if marker.last_lost_at > incoming.when:
            raise ValueError("Pending loss cannot be from a future cycle")
        streams[marker.stream_ref] = marker
    remaining = {entry.candidate.order: entry for entry in pending}
    candidates = dict(remaining)
    if incoming.byte_size <= capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES:
        candidates[incoming.candidate.order] = incoming
    priority = retry_eviction_priority(tuple(entry.candidate for entry in candidates.values()))
    delta = plan_indexed_overflow(
        incoming,
        payload_bytes=sum(entry.byte_size for entry in pending),
        capacity_bytes=capacity_bytes,
        stream_losses=streams,
        stream_loss_bytes=sum(len(m.projection().canonical_bytes) for m in stream_losses),
        global_loss=global_loss,
        superseded_states=(candidates[order] for order in priority.superseded_states),
        events=(candidates[order] for order in priority.events),
        all_entries=candidates.values(),
    )
    if delta.retained_incoming:
        remaining[incoming.candidate.order] = incoming
    for order in delta.discarded:
        remaining.pop(order, None)
    if delta.replace_streams:
        streams.clear()
    streams.update((marker.stream_ref, marker) for marker in delta.stream_updates)
    return OverflowAdmissionPlan(
        tuple(remaining),
        delta.discarded,
        tuple(streams[ref] for ref in sorted(streams)),
        delta.global_loss,
        delta.payload_bytes,
        delta.stream_loss_bytes,
    )
