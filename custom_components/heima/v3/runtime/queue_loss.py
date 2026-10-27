"""Canonical bounded overflow-loss values, without eviction or durable proof."""

from dataclasses import dataclass

from ..contracts.fact_types import FactEmissionKind, validate_fact_type
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import Location, location_key_json
from ..contracts.payloads import MAX_PAYLOAD_BYTES, PreparedPayload, freeze_persisted_projection
from .pending_facts import PreparedPendingFact
from .state_acceptance import AppendOrder

GLOBAL_LOSS_RESERVE_BYTES = MAX_PAYLOAD_BYTES
_REF_CHECK_INSTANT = EvidenceInstant("9999-12-31T23:59:59.999999+00:00")


def _stream_projection(
    stream_ref: str, first: EvidenceInstant, last: EvidenceInstant
) -> PreparedPayload:
    if type(stream_ref) is not str:
        raise TypeError("Loss stream reference must be a primitive string")
    if not stream_ref:
        raise ValueError("Loss stream reference must be nonempty")
    return freeze_persisted_projection(
        {
            "reason": "queue_overflow",
            "scope": "stream",
            "stream_ref": stream_ref,
            "first_lost_at": first,
            "last_lost_at": last,
        }
    )


def _loss_range(first: EvidenceInstant, last: EvidenceInstant) -> None:
    parse_instant(first)
    parse_instant(last)
    if last < first:
        raise ValueError("Last lost instant precedes first loss")


@dataclass(frozen=True, slots=True)
class LossStreamBinding:
    """Core staging metadata, not a persisted marker or source authority.

    The owner must durably bind stream_ref to this exact kind/WHAT/WHERE before
    or atomically with markers and preserve that mapping across generations/restart.
    No id allocation, lookup, hash identity or durability is inferred here.
    """

    stream_ref: str
    kind: FactEmissionKind
    fact_type: str
    where: Location

    def __post_init__(self) -> None:
        if type(self.kind) is not str:
            raise TypeError("Loss binding kind must be a primitive string")
        if self.kind not in ("state", "event"):
            raise ValueError("Loss binding requires state or event kind")
        validate_fact_type(self.fact_type)
        if not isinstance(self.where, Location):
            raise TypeError("Loss binding requires Location")
        owned = Location(
            self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids
        )
        location_key_json(owned)
        object.__setattr__(self, "where", owned)
        # Every canonical instant has the same byte length. Prove at staging that
        # this ref fits a complete marker, without imposing a new identifier limit.
        _stream_projection(self.stream_ref, _REF_CHECK_INSTANT, _REF_CHECK_INSTANT)


def validate_loss_stream_bindings(bindings: tuple[LossStreamBinding, ...]) -> None:
    """Validate a finite bijection; exact duplicate registrations are harmless."""
    if type(bindings) is not tuple:
        raise TypeError("Loss bindings require an immutable staged snapshot")
    by_ref: dict[str, tuple[FactEmissionKind, str, Location]] = {}
    by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
    for binding in bindings:
        if type(binding) is not LossStreamBinding:
            raise TypeError("Loss inventory requires concrete bindings")
        stream = (binding.kind, binding.fact_type, binding.where)
        previous_stream = by_ref.get(binding.stream_ref)
        if previous_stream is not None and previous_stream != stream:
            raise ValueError("Loss reference names different streams")
        previous_ref = by_stream.get(stream)
        if previous_ref is not None and previous_ref != binding.stream_ref:
            raise ValueError("One stream has conflicting loss references")
        by_ref[binding.stream_ref] = stream
        by_stream[stream] = binding.stream_ref


@dataclass(frozen=True, slots=True)
class StreamQueueLoss:
    """Closed range of discarded records, not a global recovery closing boundary."""

    stream_ref: str
    first_lost_at: EvidenceInstant
    last_lost_at: EvidenceInstant

    def __post_init__(self) -> None:
        _loss_range(self.first_lost_at, self.last_lost_at)
        self.projection()

    def projection(self) -> PreparedPayload:
        return _stream_projection(self.stream_ref, self.first_lost_at, self.last_lost_at)


def fact_queue_loss(binding: LossStreamBinding, item: PreparedPendingFact) -> StreamQueueLoss:
    """Describe one discarded fact using its pre-resolved stream binding."""
    if type(binding) is not LossStreamBinding:
        raise TypeError("Fact loss requires a staged stream binding")
    if type(item) is not PreparedPendingFact:
        raise TypeError("Fact loss requires a prepared pending fact")
    if item.candidate.kind != binding.kind:
        raise ValueError("Fact loss kind does not match its stream")
    if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
        raise ValueError("Fact loss identity does not match its stream")
    return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)


def merge_stream_losses(left: StreamQueueLoss, right: StreamQueueLoss) -> StreamQueueLoss:
    if type(left) is not StreamQueueLoss:
        raise TypeError("Loss merge requires stream markers")
    if type(right) is not StreamQueueLoss:
        raise TypeError("Loss merge requires stream markers")
    if left.stream_ref != right.stream_ref:
        raise ValueError("Cannot merge losses from different streams")
    return StreamQueueLoss(
        left.stream_ref,
        min(left.first_lost_at, right.first_lost_at),
        max(left.last_lost_at, right.last_lost_at),
    )


@dataclass(frozen=True, slots=True)
class GlobalQueueLoss:
    """One open global epoch; historical loss and invalidation remain distinct.

    last_lost_at is a discarded-record instant, never the gap's closure. A newer
    ordinary loss may postdate invalidated_at without advancing invalidation.
    """

    first_lost_at: EvidenceInstant
    last_lost_at: EvidenceInstant
    invalidated_at: EvidenceInstant
    invalidation_order: AppendOrder

    def __post_init__(self) -> None:
        _loss_range(self.first_lost_at, self.last_lost_at)
        parse_instant(self.invalidated_at)
        if self.first_lost_at > self.invalidated_at:
            raise ValueError("Global loss cannot start after its invalidation")
        if type(self.invalidation_order) is not AppendOrder:
            raise TypeError("Global invalidation requires AppendOrder")
        AppendOrder.__post_init__(self.invalidation_order)
        self.projection()

    def projection(self) -> PreparedPayload:
        return freeze_persisted_projection(
            {
                "reason": "queue_overflow",
                "scope": "global",
                "first_lost_at": self.first_lost_at,
                "last_lost_at": self.last_lost_at,
                "invalidated_at": self.invalidated_at,
                "invalidation_cycle_id": self.invalidation_order.cycle_id,
                "invalidation_ordinal": self.invalidation_order.ordinal,
            }
        )


def open_global_loss(
    first: EvidenceInstant,
    last: EvidenceInstant,
    invalidated_at: EvidenceInstant,
    order: AppendOrder,
    *,
    replaced_losses: tuple[StreamQueueLoss, ...] = (),
) -> GlobalQueueLoss:
    """Fold replaced stream markers into the one global historical extent."""
    _loss_range(first, last)
    if type(replaced_losses) is not tuple:
        raise TypeError("Replaced loss markers require an immutable snapshot")
    for loss in replaced_losses:
        if type(loss) is not StreamQueueLoss:
            raise TypeError("Replaced loss requires a stream marker")
        first = min(first, loss.first_lost_at)
        last = max(last, loss.last_lost_at)
    parse_instant(invalidated_at)
    if last > invalidated_at:
        raise ValueError("Opening cannot declare a loss from a future cycle")
    return GlobalQueueLoss(first, last, invalidated_at, order)


def extend_global_loss(
    marker: GlobalQueueLoss, first: EvidenceInstant, last: EvidenceInstant
) -> GlobalQueueLoss:
    """Ordinary new losses extend the same open epoch, not its invalidation."""
    if type(marker) is not GlobalQueueLoss:
        raise TypeError("Global extension requires an open global marker")
    _loss_range(first, last)
    return GlobalQueueLoss(
        min(marker.first_lost_at, first),
        max(marker.last_lost_at, last),
        marker.invalidated_at,
        marker.invalidation_order,
    )


def advance_global_invalidation(
    marker: GlobalQueueLoss, when: EvidenceInstant, order: AppendOrder
) -> GlobalQueueLoss:
    """Advance only for a further irreducible loss; never acknowledge a baseline."""
    if type(marker) is not GlobalQueueLoss:
        raise TypeError("Invalidation advancement requires an open global marker")
    parse_instant(when)
    if type(order) is not AppendOrder:
        raise TypeError("Invalidation advancement requires AppendOrder")
    AppendOrder.__post_init__(order)
    before = marker.invalidation_order
    position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
    if position < previous:
        raise ValueError("Global invalidation order cannot regress")
    if position == previous:
        if when != marker.invalidated_at:
            raise ValueError("One invalidation boundary must have one instant")
        return marker
    if order.cycle_id == before.cycle_id:
        if when < marker.invalidated_at:
            raise ValueError("One cycle's invalidation instants cannot regress")
    elif when <= marker.invalidated_at:
        raise ValueError("A later invalidation cycle needs a later instant")
    if when < marker.last_lost_at:
        raise ValueError("Invalidation cannot predate a known lost record")
    return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
