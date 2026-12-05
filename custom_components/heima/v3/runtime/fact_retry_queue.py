"""Serialized fact/overflow owner; no SQL, cycle completion or baseline authority."""

from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from heapq import merge
from typing import cast

from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from .eviction_index import FactEvictionIndex
from .overflow_admission import (
    OverflowEntry,
    _staged_fact_entry,
    overflow_cycle_marker_entry,
    plan_indexed_overflow,
)
from .pending_cycle_marker import PreparedPendingCycleMarker
from .pending_facts import BoundedPendingFacts, PendingFactLease, PreparedPendingFact
from .queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
    LossStreamBinding,
    StreamQueueLoss,
    open_global_loss,
    validate_loss_stream_bindings,
)
from .retry_queue_policy import QueueItemKind
from .state_acceptance import AppendOrder, CompletedCycleBoundary


@dataclass(frozen=True, slots=True)
class FactQueueAdmission:
    """Immediate outcome; diagnostics consume refs without retaining a payload list."""

    retained: bool
    discarded: tuple[AppendOrder, ...]


@dataclass(frozen=True, slots=True, init=False)
class FactQueueAttempt:
    """One worker's shared records and marker values, not a durability receipt."""

    lease: PendingFactLease | None
    stream_losses: tuple[StreamQueueLoss, ...]
    global_loss: GlobalQueueLoss | None
    boundaries: tuple[PreparedPendingCycleMarker, ...]

    def __init__(self) -> None:
        raise TypeError("Create a write attempt through its fact queue")


class FactRetryQueue:
    """Single-coordinator fact queue, with ordinary/global loss and one writer.

    The host must settle one worker before another attempt and acknowledge only
    after durable COMMIT. During a closure cut, a new global opening receives a
    marker-only attempt that must COMMIT before retained facts can be leased.
    Cycle-marker admission is shared with facts; SQL/cycle receipt authority
    still belongs to the owner that composes the matched writer callback.
    """

    def __init__(
        self,
        bindings: tuple[LossStreamBinding, ...],
        *,
        capacity_bytes: int,
        acknowledged_global_loss: GlobalQueueLoss | None = None,
        on_discard: Callable[[PreparedPendingFact], None] | None = None,
    ) -> None:
        validate_loss_stream_bindings(bindings)
        self._validate_capacity(capacity_bytes)
        self._bindings: dict[tuple[QueueItemKind, str, Location], LossStreamBinding] = {
            (binding.kind, binding.fact_type, binding.where): binding for binding in bindings
        }
        self._pending = BoundedPendingFacts(
            capacity_bytes=capacity_bytes, reserved_bytes=GLOBAL_LOSS_RESERVE_BYTES
        )
        self._boundaries: OrderedDict[AppendOrder, PreparedPendingCycleMarker] = OrderedDict()
        self._boundary_bytes = 0
        self._index = FactEvictionIndex()
        self._streams: dict[str, StreamQueueLoss] = {}
        self._stream_bytes = 0
        self._global = acknowledged_global_loss
        self._global_dirty = False
        self._active: FactQueueAttempt | None = None
        self._last: tuple[AppendOrder, EvidenceInstant] | None = None
        self._closing: tuple[CompletedCycleBoundary, GlobalQueueLoss] | None = None
        self._opening_required = False
        self._on_discard = on_discard
        self._discarded_by_stream: dict[str, int] = {}
        self._global_discarded_facts = 0
        self._global_discarded_boundaries = 0
        self._closure_new_epoch_count = 0

    @property
    def discarded_by_stream(self) -> dict[str, int]:
        return dict(self._discarded_by_stream)

    @property
    def global_discarded_counts(self) -> tuple[int, int]:
        return self._global_discarded_facts, self._global_discarded_boundaries

    @property
    def closure_new_epoch_count(self) -> int:
        return self._closure_new_epoch_count

    def _record_discarded(
        self,
        entries: tuple[PreparedPendingFact | PreparedPendingCycleMarker, ...],
        *,
        global_epoch: bool,
    ) -> None:
        for entry in entries:
            if entry.candidate.kind == "boundary":
                if global_epoch:
                    self._global_discarded_boundaries += 1
                continue
            fact_entry = cast(PreparedPendingFact, entry)
            if global_epoch:
                self._global_discarded_facts += 1
            else:
                binding = self._bindings[
                    (fact_entry.candidate.kind, fact_entry.fact.fact_type, fact_entry.fact.where)
                ]
                ref = binding.stream_ref
                self._discarded_by_stream[ref] = self._discarded_by_stream.get(ref, 0) + 1
            if self._on_discard is not None:
                self._on_discard(fact_entry)

    def reconfigure(self, bindings: tuple[LossStreamBinding, ...]) -> None:
        """Add staged bindings while retaining refs needed by pending facts."""
        combined = (*self._bindings.values(), *bindings)
        validate_loss_stream_bindings(combined)
        self._bindings.update(
            {(binding.kind, binding.fact_type, binding.where): binding for binding in bindings}
        )

    @staticmethod
    def _validate_capacity(capacity_bytes: int) -> None:
        if capacity_bytes < GLOBAL_LOSS_RESERVE_BYTES:
            raise ValueError("Queue capacity cannot contain the global reserve")

    @property
    def pending_orders(self) -> tuple[AppendOrder, ...]:
        return tuple(merge(self._pending.pending_orders, self._boundaries, key=self._position))

    @staticmethod
    def _position(order: AppendOrder) -> tuple[int, int]:
        return order.cycle_id, order.ordinal

    @property
    def queued_bytes(self) -> int:
        global_bytes = 0 if self._global is None else len(self._global.projection().canonical_bytes)
        return self._pending.queued_bytes + self._boundary_bytes + self._stream_bytes + global_bytes

    @property
    def accounted_bytes(self) -> int:
        return (
            self._pending.queued_bytes
            + self._boundary_bytes
            + self._stream_bytes
            + GLOBAL_LOSS_RESERVE_BYTES
        )

    @property
    def detached_in_flight_bytes(self) -> int:
        detached = 0
        if self._active is not None:
            detached = sum(
                boundary.byte_size
                for boundary in self._active.boundaries
                if self._boundaries.get(boundary.candidate.order) is not boundary
            )
        return self._pending.detached_in_flight_bytes + detached

    @property
    def pending_boundaries(self) -> tuple[PreparedPendingCycleMarker, ...]:
        return tuple(self._boundaries.values())

    @property
    def capacity_bytes(self) -> int:
        return self._pending.capacity_bytes

    @property
    def queued_facts(self) -> tuple[PreparedPendingFact, ...]:
        return self._pending.snapshot().items

    @property
    def stream_losses(self) -> tuple[StreamQueueLoss, ...]:
        return tuple(self._streams[ref] for ref in sorted(self._streams))

    @property
    def global_loss(self) -> GlobalQueueLoss | None:
        return self._global

    @property
    def pending_global_loss(self) -> GlobalQueueLoss | None:
        """Return only the opening or extension awaiting durable acknowledgement."""
        return self._global if self._global_dirty else None

    @property
    def closing_global_loss(self) -> GlobalQueueLoss | None:
        return None if self._closing is None else self._closing[1]

    @property
    def new_epoch_opening_required(self) -> bool:
        return self._opening_required

    def begin_global_closure(
        self, boundary: CompletedCycleBoundary, expected: GlobalQueueLoss
    ) -> None:
        """Cut the already accounted prefix before dispatching its closing write.

        The caller must supply the full producer/accounting proof and persist the
        exact closure. This queue verifies its own prefix and prevents later loss
        from extending the old, already durable marker.
        """
        if boundary.max_append_ordinal < boundary.input_barrier.max_append_ordinal:
            raise ValueError("Closure boundary precedes its intake")
        if self._closing is not None or self._active is not None:
            raise RuntimeError("Closure requires an idle queue owner")
        if self._global is not expected or self._global_dirty:
            raise ValueError("Closure requires the acknowledged global loss")
        cut = (boundary.input_barrier.cycle_id, boundary.max_append_ordinal)
        if cut <= (
            expected.invalidation_order.cycle_id,
            expected.invalidation_order.ordinal,
        ):
            raise ValueError("Closure boundary must follow global invalidation")
        if any((order.cycle_id, order.ordinal) <= cut for order in self._pending.pending_orders):
            raise ValueError("Closure prefix still has pending facts")
        if any(order.cycle_id <= boundary.input_barrier.cycle_id for order in self._boundaries):
            raise ValueError("Closure prefix still has pending continuity boundaries")
        if self._streams:
            raise ValueError("Closure prefix still has loss declarations")
        self._closing = (boundary, expected)
        self._global = None

    def complete_global_closure(self) -> None:
        """Called only after the matched closing COMMIT is durable."""
        if self._closing is None:
            raise RuntimeError("No global closure is in flight")
        self._closing = None

    def lease_new_epoch_opening(self) -> FactQueueAttempt:
        """Lease only the new opening; retained facts wait for its COMMIT."""
        if self._closing is not None or not self._opening_required:
            raise RuntimeError("New epoch opening is not ready")
        if self._active is not None:
            raise RuntimeError("A fact queue attempt is already in flight")
        if self._global is None or not self._global_dirty:
            raise RuntimeError("New epoch opening has no dirty marker")
        attempt = object.__new__(FactQueueAttempt)
        object.__setattr__(attempt, "lease", None)
        object.__setattr__(attempt, "stream_losses", ())
        object.__setattr__(attempt, "global_loss", self._global)
        object.__setattr__(attempt, "boundaries", ())
        self._active = attempt
        return attempt

    def publish_capacity(self, capacity_bytes: int) -> None:
        self._validate_capacity(capacity_bytes)
        self._pending.publish_capacity(capacity_bytes)

    def _validate_next(self, order: AppendOrder, when: EvidenceInstant) -> None:
        if self._last is None:
            return
        previous, previous_when = self._last
        if self._position(order) <= self._position(previous):
            raise ValueError("Queue append positions must increase strictly")
        if order.cycle_id == previous.cycle_id:
            if when < previous_when:
                raise ValueError("Queue instant regresses within the cycle")
        elif when <= previous_when:
            raise ValueError("A later cycle must have a later instant")

    def admit_boundary(self, item: PreparedPendingCycleMarker) -> FactQueueAdmission:
        """Charge one completed cycle marker beside facts and loss metadata."""
        order = item.candidate.order
        self._validate_next(order, item.loss_start)
        if self._closing is not None and self._position(order) <= self._position(
            AppendOrder(
                self._closing[0].input_barrier.cycle_id,
                self._closing[0].max_append_ordinal + 1,
            )
        ):
            raise ValueError("Cannot admit a boundary at or before the closure cut")
        if self.accounted_bytes + item.byte_size <= self.capacity_bytes:
            self._boundaries[order] = item
            self._boundary_bytes += item.byte_size
            self._pending._set_metadata_reserve(
                GLOBAL_LOSS_RESERVE_BYTES + self._stream_bytes + self._boundary_bytes
            )
            self._last = (order, item.loss_start)
            return FactQueueAdmission(True, ())
        incoming = overflow_cycle_marker_entry(item)
        plan = plan_indexed_overflow(
            incoming,
            payload_bytes=self._pending.queued_bytes + self._boundary_bytes,
            capacity_bytes=self.capacity_bytes,
            stream_losses=self._streams,
            stream_loss_bytes=self._stream_bytes,
            global_loss=self._global,
            superseded_states=(
                self._entry(self._pending._item(ref)) for ref in self._index.superseded_existing()
            ),
            events=(self._entry(self._pending._item(ref)) for ref in self._index.events_existing()),
            all_entries=self._all_entries(),
        )
        new_epoch = self._closing is not None and self._global is None and bool(plan.discarded)
        discarded_entries = tuple(
            item if ref == order else self._queued_item(ref) for ref in plan.discarded
        )
        marker = plan.global_loss
        if new_epoch:
            lost = discarded_entries
            first = min(
                entry.loss_start
                if isinstance(entry, PreparedPendingCycleMarker)
                else entry.fact.when
                for entry in lost
            )
            last = max(
                entry.marker.completed_at
                if isinstance(entry, PreparedPendingCycleMarker)
                else entry.fact.when
                for entry in lost
            )
            marker = open_global_loss(
                first,
                last,
                item.marker.completed_at,
                order,
                replaced_losses=tuple(self._streams.values()) + plan.stream_updates,
            )
        new_global = self._global is None and marker is not None
        removed_boundaries = tuple(
            self._boundaries[ref] for ref in plan.discarded if ref in self._boundaries
        )
        boundary_bytes = self._boundary_bytes - sum(x.byte_size for x in removed_boundaries)
        if plan.retained_incoming:
            boundary_bytes += item.byte_size
        removed = self._pending._apply_metadata_loss_delta(
            tuple(ref for ref in plan.discarded if ref != order and ref not in self._boundaries),
            payload_bytes=plan.payload_bytes - boundary_bytes,
            reserved_bytes=(
                GLOBAL_LOSS_RESERVE_BYTES
                + (0 if new_epoch else plan.stream_loss_bytes)
                + boundary_bytes
            ),
        )
        for old in removed:
            self._index.remove(old)
        for old_boundary in removed_boundaries:
            del self._boundaries[old_boundary.candidate.order]
        if plan.retained_incoming:
            self._boundaries[order] = item
        self._boundary_bytes = boundary_bytes
        if new_epoch:
            self._opening_required = True
        if plan.replace_streams or new_epoch:
            self._streams.clear()
        if not new_epoch:
            for stream_marker in plan.stream_updates:
                self._streams[stream_marker.stream_ref] = stream_marker
        self._stream_bytes = 0 if new_epoch else plan.stream_loss_bytes
        if marker is not self._global:
            self._global_dirty = True
        self._global = marker
        self._last = (order, item.loss_start)
        if new_epoch:
            self._closure_new_epoch_count += 1
        if new_global:
            self._global_discarded_facts = 0
            self._global_discarded_boundaries = 0
        self._record_discarded(discarded_entries, global_epoch=marker is not None)
        return FactQueueAdmission(plan.retained_incoming, plan.discarded)

    def admit(self, item: PreparedPendingFact) -> FactQueueAdmission:
        """Atomically decide and apply loss; ordinary append has no queue scan."""
        self._validate_next(item.candidate.order, item.fact.when)
        if self._closing is not None and (
            item.candidate.order.cycle_id,
            item.candidate.order.ordinal,
        ) <= (
            self._closing[0].input_barrier.cycle_id,
            self._closing[0].max_append_ordinal,
        ):
            raise ValueError("Cannot admit at or before a closing append boundary")
        binding = self._bindings[(item.candidate.kind, item.fact.fact_type, item.fact.where)]
        if self._pending.try_append(item):
            self._index.add(item)
            self._last = (item.candidate.order, item.fact.when)
            return FactQueueAdmission(True, ())
        include = item.byte_size <= self.capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES
        incoming = _staged_fact_entry(binding, item)
        plan = plan_indexed_overflow(
            incoming,
            payload_bytes=self._pending.queued_bytes + self._boundary_bytes,
            capacity_bytes=self.capacity_bytes,
            stream_losses=self._streams,
            stream_loss_bytes=self._stream_bytes,
            global_loss=self._global,
            superseded_states=self._entries(self._index.superseded(item, include), item),
            events=self._entries(self._index.events(item, include), item),
            all_entries=self._all_entries(),
        )
        # The old epoch is held only by _closing. The first later loss must
        # become global even when ordinary stream eviction would suffice.
        new_epoch = self._closing is not None and self._global is None and bool(plan.discarded)
        discarded_entries = tuple(
            item if order == item.candidate.order else self._queued_item(order)
            for order in plan.discarded
        )
        if new_epoch:
            lost = discarded_entries
            first = min(
                entry.loss_start
                if isinstance(entry, PreparedPendingCycleMarker)
                else entry.fact.when
                for entry in lost
            )
            last = max(
                entry.marker.completed_at
                if isinstance(entry, PreparedPendingCycleMarker)
                else entry.fact.when
                for entry in lost
            )
            marker: GlobalQueueLoss | None = open_global_loss(
                first,
                last,
                item.fact.when,
                item.candidate.order,
                replaced_losses=tuple(self._streams.values()) + plan.stream_updates,
            )
        else:
            marker = plan.global_loss
        new_global = self._global is None and marker is not None
        removed_boundaries = tuple(
            self._boundaries[order] for order in plan.discarded if order in self._boundaries
        )
        boundary_bytes = self._boundary_bytes - sum(x.byte_size for x in removed_boundaries)
        removed = self._pending._apply_loss_delta(
            item,
            tuple(
                order
                for order in plan.discarded
                if order == item.candidate.order or order not in self._boundaries
            ),
            retained=plan.retained_incoming,
            payload_bytes=plan.payload_bytes - boundary_bytes,
            reserved_bytes=(
                GLOBAL_LOSS_RESERVE_BYTES
                + (0 if new_epoch else plan.stream_loss_bytes)
                + boundary_bytes
            ),
        )
        for boundary in removed_boundaries:
            del self._boundaries[boundary.candidate.order]
        self._boundary_bytes = boundary_bytes
        if plan.retained_incoming:
            self._index.add(item)
        for old in removed:
            self._index.remove(old)
        if new_epoch:
            self._opening_required = True
        if plan.replace_streams or new_epoch:
            self._streams.clear()
        if not new_epoch:
            for stream_marker in plan.stream_updates:
                self._streams[stream_marker.stream_ref] = stream_marker
        self._stream_bytes = 0 if new_epoch else plan.stream_loss_bytes
        if marker is not self._global:
            self._global_dirty = True
        self._global = marker
        self._last = (item.candidate.order, item.fact.when)
        if new_epoch:
            self._closure_new_epoch_count += 1
        if new_global:
            self._global_discarded_facts = 0
            self._global_discarded_boundaries = 0
        self._record_discarded(discarded_entries, global_epoch=marker is not None)
        return FactQueueAdmission(plan.retained_incoming, plan.discarded)

    def _entry(self, item: PreparedPendingFact) -> OverflowEntry:
        return _staged_fact_entry(
            self._bindings[(item.candidate.kind, item.fact.fact_type, item.fact.where)],
            item,
        )

    def _queued_item(self, order: AppendOrder) -> PreparedPendingFact | PreparedPendingCycleMarker:
        boundary = self._boundaries.get(order)
        return boundary if boundary is not None else self._pending._item(order)

    def _entries(
        self, orders: Iterable[AppendOrder], incoming: PreparedPendingFact
    ) -> Iterator[OverflowEntry]:
        for order in orders:
            item = incoming if order == incoming.candidate.order else self._pending._item(order)
            yield self._entry(item)

    def _all_entries(self) -> Iterator[OverflowEntry]:
        # Global fallback drops oldest protected work. A non-oversized incoming
        # item fits by itself once older work/stream markers are removed, so it
        # can never be reached in this final tier. Oversized input is handled first.
        yield from merge(
            (self._entry(item) for item in self._pending._ordered_items()),
            (overflow_cycle_marker_entry(item) for item in self._boundaries.values()),
            key=lambda entry: self._position(entry.candidate.order),
        )

    def lease_through(self, end: AppendOrder) -> FactQueueAttempt:
        """Capture one prefix plus all pending loss markers for ordered persistence.

        A marker-only attempt uses the latest accepted order (possibly discarded).
        Host chooses a completed cycle boundary and owns SQL atomicity. No marker
        construction, dispatch or return from this method proves durable storage.
        """
        if self._closing is not None or self._opening_required:
            raise RuntimeError("Closure or new opening must settle before facts")
        if self._active is not None:
            raise RuntimeError("A fact queue attempt is already in flight")
        if self._last is None:
            raise KeyError(end)
        if (end.cycle_id, end.ordinal) > (
            self._last[0].cycle_id,
            self._last[0].ordinal,
        ):
            raise ValueError("Fact queue prefix exceeds accepted high-water")
        # The boundary may itself have been discarded; lease surviving records
        # through it, never later facts that the caller did not request.
        selected_end = self._pending.prefix_end_at_or_before(end)
        markers = self.stream_losses
        global_loss = self._global if self._global_dirty else None
        boundaries = tuple(
            boundary
            for order, boundary in self._boundaries.items()
            if self._position(order) <= self._position(end)
        )
        if selected_end is None and not boundaries and not markers and global_loss is None:
            raise KeyError(end)
        lease = None if selected_end is None else self._pending.lease_through(selected_end)
        attempt = object.__new__(FactQueueAttempt)
        object.__setattr__(attempt, "lease", lease)
        object.__setattr__(attempt, "stream_losses", markers)
        object.__setattr__(attempt, "global_loss", global_loss)
        object.__setattr__(attempt, "boundaries", boundaries)
        self._active = attempt
        return attempt

    def _require_attempt(self, attempt: FactQueueAttempt) -> None:
        if attempt is not self._active:
            raise RuntimeError("Fact queue attempt is not current")

    def retry(self, attempt: FactQueueAttempt) -> None:
        self._require_attempt(attempt)
        if attempt.lease is not None:
            self._pending.retry(attempt.lease)
        self._active = None

    def acknowledge(self, attempt: FactQueueAttempt, *, preserve_losses: bool = False) -> None:
        """Trusted success bookkeeping; no baseline validity or closure receipt."""
        self._require_attempt(attempt)
        if attempt.lease is not None:
            for item in attempt.lease.items:
                # A worker can still hold items removed by overflow. Its late
                # success must not remove a different index entry or revive loss.
                if self._pending._contains(item.candidate.order):
                    self._index.remove(item)
            self._pending.acknowledge(attempt.lease)
        for boundary in attempt.boundaries:
            if self._boundaries.get(boundary.candidate.order) is boundary:
                del self._boundaries[boundary.candidate.order]
                self._boundary_bytes -= boundary.byte_size
        if not preserve_losses:
            for marker in attempt.stream_losses:
                if self._streams.get(marker.stream_ref) is marker:
                    del self._streams[marker.stream_ref]
                    self._stream_bytes -= len(marker.projection().canonical_bytes)
            if attempt.global_loss is not None and attempt.global_loss is self._global:
                self._global_dirty = False
                self._opening_required = False
        self._pending._set_metadata_reserve(
            GLOBAL_LOSS_RESERVE_BYTES + self._stream_bytes + self._boundary_bytes
        )
        self._active = None
