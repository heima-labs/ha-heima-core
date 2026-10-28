"""Resolve one Layer-3 FactSlot against an already composed producer inventory.

This is a source prerequisite, not SampleBinding admission. Family contracts,
value filters, retention, history requirements and learner scope remain with the
future Layer-3 stager.
"""

from dataclasses import dataclass
from typing import Literal

from ..contracts.fact_types import fact_type_matches, validate_fact_type
from ..contracts.location import Location
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class FactSlot:
    fact_type: str
    where: Location

    def __post_init__(self) -> None:
        validate_fact_type(self.fact_type)
        if type(self.where) is not Location:
            raise TypeError("FactSlot needs an exact Location")
        Location.__post_init__(self.where)


@dataclass(frozen=True, slots=True, init=False)
class ResolvedFactSlot:
    source: FactSlot
    owner_id: str
    emission_kind: Literal["state", "event"]

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Resolve a FactSlot against composed claims")


def resolve_state_fact_slot(
    slot: FactSlot,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> ResolvedFactSlot:
    """Check an exact state producer without admitting a learner."""
    if type(slot) is not FactSlot or type(producers) is not ComposedFactProducers:
        raise TypeError("FactSlot resolution needs a concrete slot and composed claims")
    FactSlot.__post_init__(slot)
    if type(room_ids) is not frozenset or type(zone_ids) is not frozenset:
        raise TypeError("FactSlot resolution needs frozen room and zone inventories")
    where = slot.where
    if where.scope == "room" and where.room_id not in room_ids:
        raise ValueError("FactSlot names an unknown room")
    if where.scope == "zone" and where.zone_id not in zone_ids:
        raise ValueError("FactSlot names an unknown zone")
    if where.scope == "rooms":
        assert where.room_ids is not None
        if not where.room_ids.issubset(room_ids):
            raise ValueError("FactSlot names unknown rooms")

    matches = tuple(
        claim
        for claim in producers.type_claims
        if fact_type_matches(claim.fact_type_pattern, slot.fact_type)
    )
    if not matches:
        raise ValueError("FactSlot has no producer claim")
    owner_id, emission_kind = matches[0].owner_id, matches[0].emission_kind
    if any(
        (claim.owner_id, claim.emission_kind) != (owner_id, emission_kind) for claim in matches[1:]
    ):
        raise ValueError("FactSlot producer claims are ambiguous")
    if emission_kind != "state":
        raise ValueError("FactSlot producer has the wrong persistence kind")
    if not any(
        claim.fact_type == slot.fact_type
        and claim.where == slot.where
        and claim.owner_id == owner_id
        for claim in producers.state_claims
    ):
        raise ValueError("FactSlot has no exact state producer")
    resolved = object.__new__(ResolvedFactSlot)
    object.__setattr__(resolved, "source", slot)
    object.__setattr__(resolved, "owner_id", owner_id)
    object.__setattr__(resolved, "emission_kind", "state")
    return resolved


def resolve_event_fact_slot(
    slot: FactSlot,
    producers: ComposedFactProducers,
    *,
    room_ids: frozenset[str],
    zone_ids: frozenset[str],
) -> ResolvedFactSlot:
    """Require an exact staged event producer before any historical event read."""
    if type(slot) is not FactSlot or type(producers) is not ComposedFactProducers:
        raise TypeError("FactSlot resolution needs a concrete slot and composed claims")
    FactSlot.__post_init__(slot)
    if type(room_ids) is not frozenset or type(zone_ids) is not frozenset:
        raise TypeError("FactSlot resolution needs frozen room and zone inventories")
    where = slot.where
    if where.scope == "room" and where.room_id not in room_ids:
        raise ValueError("FactSlot names an unknown room")
    if where.scope == "zone" and where.zone_id not in zone_ids:
        raise ValueError("FactSlot names an unknown zone")
    if where.scope == "rooms":
        assert where.room_ids is not None
        if not where.room_ids.issubset(room_ids):
            raise ValueError("FactSlot names unknown rooms")

    matches = tuple(
        claim
        for claim in producers.type_claims
        if fact_type_matches(claim.fact_type_pattern, slot.fact_type)
    )
    if not matches:
        raise ValueError("FactSlot has no producer claim")
    owner_id, emission_kind = matches[0].owner_id, matches[0].emission_kind
    if any(
        (claim.owner_id, claim.emission_kind) != (owner_id, emission_kind) for claim in matches[1:]
    ):
        raise ValueError("FactSlot producer claims are ambiguous")
    if emission_kind != "event":
        raise ValueError("FactSlot producer has the wrong persistence kind")
    claim = producers.event_by_key.get((slot.fact_type, slot.where))
    if claim is None or claim.owner_id != owner_id:
        raise ValueError("FactSlot has no exact event producer")
    resolved = object.__new__(ResolvedFactSlot)
    object.__setattr__(resolved, "source", slot)
    object.__setattr__(resolved, "owner_id", owner_id)
    object.__setattr__(resolved, "emission_kind", "event")
    return resolved
