"""Pure retry-queue sizing and eviction priority; no queue or durability claim."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import FactIdentityKey
from ..contracts.house_facts import HouseFact
from .state_acceptance import AppendOrder

_QUEUE_FLOOR_BYTES = 32 * 1024 * 1024
_MEMORY_SHARE_DENOMINATOR = 20

type QueueItemKind = Literal["state", "event", "boundary"]


@dataclass(frozen=True, slots=True)
class RetryQueueBudget:
    """Calculation result; its owner applies it on health-snapshot publication."""

    capacity_bytes: int
    source: Literal["floor", "memory_limit"]


def retry_queue_budget(enforceable_memory_limit_bytes: int | None) -> RetryQueueBudget:
    """Resolve exact integer-byte capacity from an explicit enforceable limit.

    None means absent/unenforceable. Probe capability/failure normalization belongs
    to the health adapter. Integer division expresses byte indivisibility without
    floating-point loss; the source uses the exact rational comparison.
    """
    if enforceable_memory_limit_bytes is None:
        return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
    if type(enforceable_memory_limit_bytes) is not int:
        raise TypeError("Enforceable memory limit must be integer bytes or None")
    if enforceable_memory_limit_bytes <= 0:
        raise ValueError("Enforceable memory limit must be positive")
    if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
        return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
    return RetryQueueBudget(
        enforceable_memory_limit_bytes // _MEMORY_SHARE_DENOMINATOR, "memory_limit"
    )


def queued_fact_bytes(fact: HouseFact, order: AppendOrder) -> bytes:
    """Canonical full-fact/order accounting envelope, not fact/source admission.

    The future queue owner supplies an admitted immutable fact and assigned order,
    stores these bytes once and includes pending continuity/loss metadata bytes
    separately. Returning bytes does not enqueue, acknowledge, or permit replay.
    """
    if type(fact) is not HouseFact:
        raise TypeError("Queue accounting requires a concrete HouseFact")
    if type(order) is not AppendOrder:
        raise TypeError("Queue accounting requires a concrete AppendOrder")
    AppendOrder.__post_init__(order)
    return canonical_json_bytes({"fact": fact, "order": order})


@dataclass(frozen=True, slots=True)
class RetryEvictionCandidate:
    """Transient queue-index metadata; never another payload journal or receipt."""

    order: AppendOrder
    kind: QueueItemKind
    state_key: FactIdentityKey | None = None

    def __post_init__(self) -> None:
        if type(self.order) is not AppendOrder:
            raise TypeError("Eviction candidate requires AppendOrder")
        AppendOrder.__post_init__(self.order)
        if type(self.kind) is not str:
            raise TypeError("Queue item kind must be a primitive string")
        if self.kind not in ("state", "event", "boundary"):
            raise ValueError("Unknown queue item kind")
        if self.kind == "state":
            if type(self.state_key) is not FactIdentityKey:
                raise TypeError("A state candidate requires its state identity key")
        elif self.state_key is not None:
            raise ValueError("Non-state items cannot carry a state identity key")


@dataclass(frozen=True, slots=True)
class RetryEvictionPriority:
    """FIFO tiers; protected entries require an accounted global invalidation.

    Only references to original append positions, never copied fact payloads.
    This result is neither a loss declaration nor permission to drop a prefix
    without accounting for the canonical bytes of the resulting loss markers.
    """

    superseded_states: tuple[AppendOrder, ...]
    events: tuple[AppendOrder, ...]
    protected: tuple[AppendOrder, ...]


def retry_eviction_priority(
    candidates: tuple[RetryEvictionCandidate, ...],
) -> RetryEvictionPriority:
    """Partition a queue snapshot in O(n), only when overflow requires selection.

    The queue owner passes every pending/in-flight item in coordinator order,
    matching these references to its stable index; safe treatment of a writer
    snapshot/late receipt remains that owner's responsibility. A single oversized
    incoming item is handled immediately by that owner, not by this partition.
    """
    if type(candidates) is not tuple:
        raise TypeError("Eviction selection requires an immutable candidate snapshot")
    previous: tuple[int, int] | None = None
    for candidate in candidates:
        if type(candidate) is not RetryEvictionCandidate:
            raise TypeError("Eviction selection requires concrete candidates")
        position = (candidate.order.cycle_id, candidate.order.ordinal)
        if previous is not None:
            if position <= previous:
                raise ValueError("Queue append positions must increase strictly")
        previous = position
    seen: set[FactIdentityKey] = set()
    superseded: list[AppendOrder] = []
    events: list[AppendOrder] = []
    protected: list[AppendOrder] = []
    for candidate in reversed(candidates):
        if candidate.kind == "state":
            assert candidate.state_key is not None  # Validated immutable candidate.
            if candidate.state_key in seen:
                superseded.append(candidate.order)
            else:
                seen.add(candidate.state_key)
                protected.append(candidate.order)
        elif candidate.kind == "event":
            events.append(candidate.order)
        else:
            protected.append(candidate.order)
    return RetryEvictionPriority(
        tuple(reversed(superseded)), tuple(reversed(events)), tuple(reversed(protected))
    )
