"""Validate Layer-0 current-cycle history read declarations at generation staging.

This checks declared producers and an explicit effective in-memory retention snapshot.
It neither builds a FrozenHistoryView nor certifies observation coverage.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.fact_types import validate_fact_type
from ..contracts.location import Location
from ..contracts.timing import Window
from .producer_staging import ComposedFactProducers


@dataclass(frozen=True, slots=True)
class StateBufferStream:
    key: FactIdentityKey

    def __post_init__(self) -> None:
        if type(self.key) is not FactIdentityKey:
            raise TypeError("State buffer stream needs a state identity key")
        object.__setattr__(self, "key", state_identity_key(self.key.fact_type, self.key.where))


@dataclass(frozen=True, slots=True)
class EventBufferStream:
    fact_type: str
    where: Location

    def __post_init__(self) -> None:
        validate_fact_type(self.fact_type)
        if type(self.where) is not Location:
            raise TypeError("Event buffer stream needs an exact Location")
        Location.__post_init__(self.where)
        object.__setattr__(
            self,
            "where",
            Location(self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids),
        )


BufferStream = StateBufferStream | EventBufferStream
SliceKind = Literal["state_timeline", "event_occurrences"]


@dataclass(frozen=True, slots=True)
class HistoryViewRequirement:
    requirement_id: str
    stream: BufferStream
    horizon: Window
    slice_kind: SliceKind

    def __post_init__(self) -> None:
        if type(self.requirement_id) is not str:
            raise TypeError("History requirement id needs a primitive string")
        if not self.requirement_id:
            raise ValueError("History requirement id must be nonempty")
        canonical_json_bytes(self.requirement_id)
        if type(self.stream) is StateBufferStream:
            StateBufferStream.__post_init__(self.stream)
        elif type(self.stream) is EventBufferStream:
            EventBufferStream.__post_init__(self.stream)
        else:
            raise TypeError("History requirement needs a state or event stream")
        if type(self.horizon) is not Window:
            raise TypeError("History requirement needs a positive Window")
        object.__setattr__(self, "horizon", Window(self.horizon.seconds))
        if type(self.slice_kind) is not str or self.slice_kind not in (
            "state_timeline",
            "event_occurrences",
        ):
            raise ValueError("History requirement has an invalid slice kind")


@dataclass(frozen=True, slots=True, init=False)
class StagedHistoryViewRequirement:
    requirement: HistoryViewRequirement
    owner_id: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise TypeError("Stage a history requirement before use")


def stage_history_view_requirements(
    requirements: tuple[HistoryViewRequirement, ...],
    *,
    producers: ComposedFactProducers,
    retained_horizons: Mapping[BufferStream, Window],
) -> tuple[StagedHistoryViewRequirement, ...]:
    """Stage the active union against exact producer and retained-stream inventories.

    The caller provides effective per-stream retention after all buffer declarations
    have been composed. No 15-minute default or unapproved absolute cap is inferred.
    """
    if type(requirements) is not tuple or type(producers) is not ComposedFactProducers:
        raise TypeError("History staging needs a tuple and composed producers")
    if not isinstance(retained_horizons, Mapping):
        raise TypeError("History staging needs an effective retention mapping")
    seen: set[str] = set()
    staged: list[StagedHistoryViewRequirement] = []
    for item in requirements:
        if type(item) is not HistoryViewRequirement:
            raise TypeError("History staging needs concrete requirements")
        HistoryViewRequirement.__post_init__(item)
        if item.requirement_id in seen:
            raise ValueError("Duplicate history requirement id")
        seen.add(item.requirement_id)
        stream = item.stream
        if type(stream) is StateBufferStream:
            if item.slice_kind != "state_timeline":
                raise ValueError("State stream needs state timeline slice kind")
            key = stream.key
            owners = {
                claim.owner_id
                for claim in producers.state_claims
                if claim.fact_type == key.fact_type and claim.where == key.where
            }
        else:
            assert type(stream) is EventBufferStream
            if item.slice_kind != "event_occurrences":
                raise ValueError("Event stream needs event occurrences slice kind")
            event = producers.event_by_key.get((stream.fact_type, stream.where))
            owners = {event.owner_id} if event is not None else set()
        if len(owners) != 1:
            raise ValueError("History requirement stream has no unique registered producer")
        retained = retained_horizons.get(stream)
        if retained is None:
            raise ValueError("History requirement stream has no retained horizon")
        if type(retained) is not Window:
            raise TypeError("Retained horizon needs a Window")
        Window.__post_init__(retained)
        if item.horizon.seconds > retained.seconds:
            raise ValueError("History requirement exceeds retained horizon")
        resolved = object.__new__(StagedHistoryViewRequirement)
        object.__setattr__(resolved, "requirement", item)
        object.__setattr__(resolved, "owner_id", next(iter(owners)))
        staged.append(resolved)
    return tuple(staged)
