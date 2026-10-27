"""Bounded pending-fact storage and prefix handoff, before overflow integration."""

from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass

from ..contracts.fact_state import fact_identity_key
from ..contracts.fact_types import FactEmissionKind
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from .retry_queue_policy import RetryEvictionCandidate, queued_fact_bytes
from .state_acceptance import AppendOrder


@dataclass(frozen=True, slots=True, init=False)
class PreparedPendingFact:
    fact: HouseFact
    candidate: RetryEvictionCandidate
    encoded: bytes

    def __init__(self) -> None:
        raise TypeError("Use prepare_pending_fact with an admitted immutable fact")

    @property
    def byte_size(self) -> int:
        return len(self.encoded)


def prepare_pending_fact(
    fact: HouseFact, order: AppendOrder, kind: FactEmissionKind
) -> PreparedPendingFact:
    """Prepare bytes once; caller owns source/generation/kind admission.

    Event-family append-once checks remain upstream; arbitrary repeated events
    are not deduplicated. No enqueue, receipt, state comparison or I/O occurs.
    """
    if type(kind) is not str:
        raise TypeError("Pending fact kind must be a primitive string")
    if kind not in ("state", "event"):
        raise ValueError("Pending facts require state or event kind")
    encoded = queued_fact_bytes(fact, order)
    candidate = RetryEvictionCandidate(
        order, kind, fact_identity_key(fact) if kind == "state" else None
    )
    prepared = object.__new__(PreparedPendingFact)
    object.__setattr__(prepared, "fact", fact)
    object.__setattr__(prepared, "candidate", candidate)
    object.__setattr__(prepared, "encoded", encoded)
    return prepared


@dataclass(frozen=True, slots=True, init=False)
class PendingFactLease:
    """An in-memory prefix identity, never proof of cycle/storage completion."""

    items: tuple[PreparedPendingFact, ...]
    byte_size: int

    def __init__(self) -> None:
        raise TypeError("Lease a pending prefix through its owning container")


@dataclass(frozen=True, slots=True, init=False)
class PendingFactSnapshot:
    """Pressure-time view, not a lease or durable receipt.

    Items share the original prepared facts. last_accepted survives a drained
    queue; lease identifies in-flight references still included in queued_bytes.
    """

    items: tuple[PreparedPendingFact, ...]
    queued_bytes: int
    capacity_bytes: int
    reserved_bytes: int
    last_accepted: tuple[AppendOrder, EvidenceInstant] | None
    lease: PendingFactLease | None
    _revision: object

    def __init__(self) -> None:
        raise TypeError("Take a pressure snapshot through its owning container")


def _positive_capacity(capacity_bytes: int) -> None:
    if type(capacity_bytes) is not int:
        raise TypeError("Pending capacity requires integer bytes")
    if capacity_bytes <= 0:
        raise ValueError("Pending capacity must be positive")


class BoundedPendingFacts:
    """Serialized coordinator-owned storage, not an overflow-complete queue.

    Capacity comes from the published retry budget; reserved bytes come from the
    future continuity/global-marker owner. Failed capacity checks retain nothing
    and must be handled by that owner before connecting ordinary live admission.
    In-flight facts remain counted. No automatic eviction or worker-thread access.
    """

    def __init__(self, *, capacity_bytes: int, reserved_bytes: int) -> None:
        _positive_capacity(capacity_bytes)
        if type(reserved_bytes) is not int:
            raise TypeError("Metadata reserve requires integer bytes")
        if reserved_bytes < 0:
            raise ValueError("Metadata reserve cannot be negative")
        if reserved_bytes > capacity_bytes:
            raise ValueError("Initial metadata reserve exceeds capacity")
        self._capacity = capacity_bytes
        self._reserve = reserved_bytes
        self._items: OrderedDict[AppendOrder, PreparedPendingFact] = OrderedDict()
        self._bytes = 0
        self._last: tuple[AppendOrder, EvidenceInstant] | None = None
        self._active: PendingFactLease | None = None
        self._revision = object()

    @property
    def queued_bytes(self) -> int:
        return self._bytes

    @property
    def capacity_bytes(self) -> int:
        return self._capacity

    @property
    def reserved_bytes(self) -> int:
        return self._reserve

    @property
    def pending_orders(self) -> tuple[AppendOrder, ...]:
        return tuple(self._items)

    def snapshot(self) -> PendingFactSnapshot:
        """Allocate an O(n) reference view only when the coordinator needs one."""
        view = object.__new__(PendingFactSnapshot)
        object.__setattr__(view, "items", tuple(self._items.values()))
        object.__setattr__(view, "queued_bytes", self._bytes)
        object.__setattr__(view, "capacity_bytes", self._capacity)
        object.__setattr__(view, "reserved_bytes", self._reserve)
        object.__setattr__(view, "last_accepted", self._last)
        object.__setattr__(view, "lease", self._active)
        object.__setattr__(view, "_revision", self._revision)
        return view

    def require_snapshot(self, view: PendingFactSnapshot) -> None:
        """Reject foreign/stale views; no awaiting is safe before future mutation.

        This fences only this container, not separate loss metadata or durable
        validity. A complete admission owner must fence their joint state too.
        """
        if type(view) is not PendingFactSnapshot:
            raise TypeError("Pending decision requires a concrete snapshot")
        if view._revision is not self._revision:
            raise RuntimeError("Pending decision snapshot is no longer current")

    @property
    def detached_in_flight_bytes(self) -> int:
        """Canonical bytes pinned only by the one worker lease; O(lease size)."""
        if self._active is None:
            return 0
        return sum(
            item.byte_size for item in self._active.items if item.candidate.order not in self._items
        )

    def _set_metadata_reserve(self, reserved_bytes: int) -> None:
        # Only the joint queue owner calls this after computing marker bytes.
        if type(reserved_bytes) is not int:
            raise TypeError("Metadata reserve requires integer bytes")
        if reserved_bytes < 0:
            raise ValueError("Metadata reserve cannot be negative")
        self._reserve = reserved_bytes
        self._revision = object()

    def _retain_after_overflow(
        self,
        view: PendingFactSnapshot,
        incoming: PreparedPendingFact,
        retained: tuple[AppendOrder, ...],
        *,
        reserved_bytes: int,
    ) -> None:
        """Internal joint-owner application, never a public loss declaration.

        Caller computed complete loss metadata; order is revalidated here.
        Validate all replacement state before mutation. Keep the active worker lease
        alive; completion reconciles only its surviving records. Never await here.
        """
        self.require_snapshot(view)
        self._validate_append(incoming)
        if type(retained) is not tuple:
            raise TypeError("Overflow retention requires an immutable order tuple")
        if type(reserved_bytes) is not int:
            raise TypeError("Metadata reserve requires integer bytes")
        if reserved_bytes < 0:
            raise ValueError("Metadata reserve cannot be negative")
        available = {item.candidate.order: item for item in (*view.items, incoming)}
        chosen: OrderedDict[AppendOrder, PreparedPendingFact] = OrderedDict()
        previous: tuple[int, int] | None = None
        for order in retained:
            if type(order) is not AppendOrder:
                raise TypeError("Overflow retention requires AppendOrder")
            position = (order.cycle_id, order.ordinal)
            if previous is not None:
                if position <= previous:
                    raise ValueError("Overflow retention must preserve strict order")
            chosen[order] = available[order]
            previous = position
        byte_size = sum(item.byte_size for item in chosen.values())
        if byte_size + reserved_bytes > self._capacity:
            raise ValueError("Overflow retention exceeds queue capacity")
        self._items = chosen
        self._bytes = byte_size
        self._reserve = reserved_bytes
        self._last = (incoming.candidate.order, incoming.fact.when)
        self._revision = object()

    def _contains(self, order: AppendOrder) -> bool:
        return order in self._items

    def _item(self, order: AppendOrder) -> PreparedPendingFact:
        return self._items[order]

    def _ordered_items(self) -> Iterator[PreparedPendingFact]:
        # Serialized owner only; finish planning before any mutation.
        return iter(self._items.values())

    def _apply_loss_delta(
        self,
        incoming: PreparedPendingFact,
        discarded: tuple[AppendOrder, ...],
        *,
        retained: bool,
        payload_bytes: int,
        reserved_bytes: int,
    ) -> tuple[PreparedPendingFact, ...]:
        """Internal joint-owner delta; validate affected refs before any mutation.

        No snapshot/rebuild of retained records. The active lease pins its original
        tuple; later settlement still reconciles only surviving pending references.
        """
        self._validate_append(incoming)
        if type(discarded) is not tuple:
            raise TypeError("Discard delta requires immutable orders")
        if type(retained) is not bool:
            raise TypeError("Retention requires a boolean")
        if type(payload_bytes) is not int:
            raise TypeError("Payload bytes require an integer")
        if type(reserved_bytes) is not int:
            raise TypeError("Metadata reserve requires integer bytes")
        if reserved_bytes < 0:
            raise ValueError("Metadata reserve cannot be negative")
        seen: set[AppendOrder] = set()
        removed = []
        for order in discarded:
            if type(order) is not AppendOrder:
                raise TypeError("Discard delta requires AppendOrder")
            if order in seen:
                raise ValueError("Discard delta repeats an order")
            seen.add(order)
            if order != incoming.candidate.order:
                removed.append(self._items[order])
        if retained == (incoming.candidate.order in seen):
            raise ValueError("Incoming retention conflicts with discarded orders")
        actual = self._bytes - sum(item.byte_size for item in removed)
        if retained:
            actual += incoming.byte_size
        if payload_bytes != actual:
            raise ValueError("Discard delta has inconsistent payload accounting")
        if actual + reserved_bytes > self._capacity:
            raise ValueError("Discard delta exceeds queue capacity")
        for item in removed:
            del self._items[item.candidate.order]
        if retained:
            self._items[incoming.candidate.order] = incoming
        self._bytes = actual
        self._reserve = reserved_bytes
        self._last = (incoming.candidate.order, incoming.fact.when)
        self._revision = object()
        return tuple(removed)

    def _apply_metadata_loss_delta(
        self,
        discarded: tuple[AppendOrder, ...],
        *,
        payload_bytes: int,
        reserved_bytes: int,
    ) -> tuple[PreparedPendingFact, ...]:
        """Apply fact evictions caused by one external continuity item."""
        if type(discarded) is not tuple:
            raise TypeError("Metadata discard delta requires immutable orders")
        if type(payload_bytes) is not int or type(reserved_bytes) is not int:
            raise TypeError("Metadata byte accounting requires integers")
        if reserved_bytes < 0:
            raise ValueError("Metadata reserve cannot be negative")
        if len(set(discarded)) != len(discarded):
            raise ValueError("Metadata discard delta repeats an order")
        removed = tuple(self._items[order] for order in discarded)
        actual = self._bytes - sum(item.byte_size for item in removed)
        if actual != payload_bytes or actual + reserved_bytes > self._capacity:
            raise ValueError("Metadata discard delta has inconsistent byte accounting")
        for order in discarded:
            del self._items[order]
        self._bytes = actual
        self._reserve = reserved_bytes
        self._revision = object()
        return removed

    def publish_capacity(self, capacity_bytes: int) -> None:
        """Apply the latest health-derived budget, without retroactive discards."""
        _positive_capacity(capacity_bytes)
        self._capacity = capacity_bytes
        self._revision = object()

    def _validate_append(self, item: PreparedPendingFact) -> None:
        if type(item) is not PreparedPendingFact:
            raise TypeError("Pending storage requires a prepared fact")
        order = item.candidate.order
        position = (order.cycle_id, order.ordinal)
        if self._last is not None:
            before, previous_when = self._last
            if position <= (before.cycle_id, before.ordinal):
                raise ValueError("Pending append positions must increase strictly")
            if order.cycle_id == before.cycle_id:
                if item.fact.when < previous_when:
                    raise ValueError("Pending instant regresses within the cycle")
            elif item.fact.when <= previous_when:
                raise ValueError("A later cycle must have a later instant")

    def try_append(self, item: PreparedPendingFact) -> bool:
        """Return False if overflow handling is needed; never silently lose data.

        This signal is not the whole §4.6 admission policy. Keep it inside the
        future queue controller, which must account losses and global invalidation.
        """
        self._validate_append(item)
        order = item.candidate.order
        if self._bytes + self._reserve + item.byte_size > self._capacity:
            return False
        self._items[order] = item
        self._bytes += item.byte_size
        self._last = (order, item.fact.when)
        self._revision = object()
        return True

    def prefix_end_at_or_before(self, end: AppendOrder) -> AppendOrder | None:
        """Find a retained prefix without materializing the whole pending index."""
        if type(end) is not AppendOrder:
            raise TypeError("Pending prefix boundary requires AppendOrder")
        selected = None
        for order in self._items:
            if (order.cycle_id, order.ordinal) > (end.cycle_id, end.ordinal):
                break
            selected = order
        return selected

    def lease_through(self, end: AppendOrder) -> PendingFactLease:
        """Hand off a prefix; owner chooses its full completed cycle boundary.

        No record is removed. Only one writer prefix may be active. A lease does
        not group cycles or create/acknowledge a CycleCommitMarker.
        """
        if self._active is not None:
            raise RuntimeError("A pending prefix is already in flight")
        if type(end) is not AppendOrder:
            raise TypeError("Pending prefix end requires AppendOrder")
        if end not in self._items:
            raise KeyError(end)
        selected: list[PreparedPendingFact] = []
        size = 0
        for order, item in self._items.items():
            selected.append(item)
            size += item.byte_size
            if order == end:
                break
        lease = object.__new__(PendingFactLease)
        object.__setattr__(lease, "items", tuple(selected))
        object.__setattr__(lease, "byte_size", size)
        self._active = lease
        self._revision = object()
        return lease

    def _require_lease(self, lease: PendingFactLease) -> None:
        if type(lease) is not PendingFactLease:
            raise TypeError("Pending completion requires a prefix lease")
        if lease is not self._active:
            raise RuntimeError("Pending prefix lease is not current")

    def retry(self, lease: PendingFactLease) -> None:
        """Release a failed/uncertain writer attempt, retaining its ordered facts."""
        self._require_lease(lease)
        self._active = None
        self._revision = object()

    def acknowledge(self, lease: PendingFactLease) -> None:
        """Bookkeeping after durable success; only the trusted host may call this.

        SQLiteTransactionWriter returns after COMMIT; its future host must dispatch
        that success back to this serialized coordinator. No durability is inferred
        from this method's argument or from queue/lease construction.
        """
        self._require_lease(lease)
        for item in lease.items:
            retained = self._items.pop(item.candidate.order, None)
            if retained is not None:
                self._bytes -= retained.byte_size
        self._active = None
        self._revision = object()
