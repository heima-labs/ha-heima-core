"""Classify removal of exact CA4-159 event producer dependencies."""

from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import validate_fact_type
from ..contracts.location import Location
from .composed_impact import ComposedImpactEntry
from .producer_staging import ComposedFactProducers

type EventSourceClaim = tuple[str, Location]


@dataclass(frozen=True, slots=True)
class EventConsumerBinding:
    layer: str
    consumer_id: str
    source: EventSourceClaim

    def __post_init__(self) -> None:
        ComposedImpactEntry(self.layer, self.consumer_id, "breaking", "event source")
        if (
            type(self.source) is not tuple
            or len(self.source) != 2
            or type(self.source[0]) is not str
            or type(self.source[1]) is not Location
        ):
            raise ValueError("Event consumer needs an exact source claim")
        validate_fact_type(self.source[0])
        Location.__post_init__(self.source[1])


def aggregate_event_consumer_impacts(
    bindings: tuple[EventConsumerBinding, ...],
    active: ComposedFactProducers,
    candidate: ComposedFactProducers,
) -> tuple[ComposedImpactEntry, ...]:
    """Mark an existing event consumer breaking when its exact producer disappears."""
    if type(bindings) is not tuple:
        raise TypeError("Event consumer inventory needs an immutable tuple")
    if type(active) is not ComposedFactProducers or type(candidate) is not ComposedFactProducers:
        raise TypeError("Event impact needs staged producer inventories")
    seen: set[tuple[str, str, EventSourceClaim]] = set()
    impacts: dict[tuple[str, str], set[str]] = {}
    for binding in bindings:
        if type(binding) is not EventConsumerBinding:
            raise TypeError("Event consumer inventory needs concrete bindings")
        EventConsumerBinding.__post_init__(binding)
        identity = (binding.layer, binding.consumer_id)
        exact = (*identity, binding.source)
        if exact in seen:
            raise ValueError("Consumer repeats an exact event source binding")
        seen.add(exact)
        old = active.event_by_key.get(binding.source)
        if old is None:
            raise ValueError("Event consumer active event producer missing")
        new = candidate.event_by_key.get(binding.source)
        reason = None
        if new is None:
            reason = "event producer missing"
        elif new.owner_id != old.owner_id:
            reason = "event producer owner changed"
        if reason is not None:
            fact_type, where = binding.source
            impacts.setdefault(identity, set()).add(f"{reason}: {fact_type} at {where.key}")
    return tuple(
        ComposedImpactEntry(
            layer,
            consumer_id,
            "breaking",
            causes[0] if len(causes) == 1 else canonical_json_bytes(causes).decode("utf-8"),
        )
        for (layer, consumer_id), cause_set in sorted(impacts.items())
        for causes in (tuple(sorted(cause_set)),)
    )
