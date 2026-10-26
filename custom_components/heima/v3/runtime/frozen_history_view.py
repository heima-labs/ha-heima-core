"""Frozen, consumer-scoped projection of owner-certified short-term history.

The caller must capture bounded records and certify interval coverage while holding
its cycle barrier. This module cannot infer coverage from retained records alone.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.fact_state import state_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.instants import parse_instant
from .history_view_requirement_staging import (
    EventBufferStream,
    StagedHistoryViewRequirement,
    StateBufferStream,
)
from .state_acceptance import AppendOrder


@dataclass(frozen=True, slots=True)
class CapturedHistoryRecord:
    fact: HouseFact
    order: AppendOrder

    def __post_init__(self) -> None:
        if type(self.fact) is not HouseFact or type(self.order) is not AppendOrder:
            raise TypeError("History capture needs a fact and append order")
        AppendOrder.__post_init__(self.order)
        parse_instant(self.fact.when)


@dataclass(frozen=True, slots=True)
class CertifiedHistorySlice:
    """A barrier owner's explicit completeness decision for one staged requirement."""

    requirement_id: str
    records: tuple[CapturedHistoryRecord, ...]
    complete: bool

    def __post_init__(self) -> None:
        if type(self.requirement_id) is not str or not self.requirement_id:
            raise ValueError("History capture needs a requirement id")
        if type(self.records) is not tuple:
            raise TypeError("History capture records must be immutable")
        if type(self.complete) is not bool:
            raise TypeError("History capture completeness must be boolean")
        for record in self.records:
            if type(record) is not CapturedHistoryRecord:
                raise TypeError("History capture needs ordered facts")
            CapturedHistoryRecord.__post_init__(record)


@dataclass(frozen=True, slots=True, init=False)
class FrozenHistoryReader:
    requirement_ids: frozenset[str]
    _slices: Mapping[str, tuple[HouseFact, ...] | None]

    def __init__(self) -> None:
        raise TypeError("Obtain a reader from the frozen history view")

    def read(self, requirement_id: str) -> tuple[HouseFact, ...] | None:
        try:
            return self._slices[requirement_id]
        except KeyError as error:
            raise ValueError("History requirement was not declared by this consumer") from error


@dataclass(frozen=True, slots=True, init=False)
class FrozenHistoryView:
    barrier: CycleInputBarrier
    requirement_ids: frozenset[str]
    _readers: Mapping[str, FrozenHistoryReader]

    def __init__(self) -> None:
        raise TypeError("Freeze a staged history view at its intake barrier")

    def reader_for(self, consumer_id: str) -> FrozenHistoryReader:
        """Coordinator distributes this scoped reader to the declaring consumer."""
        try:
            return self._readers[consumer_id]
        except KeyError as error:
            raise ValueError("History consumer has no declared requirements") from error


def freeze_history_view(
    barrier: CycleInputBarrier,
    declarations: Mapping[str, tuple[StagedHistoryViewRequirement, ...]],
    captures: tuple[CertifiedHistorySlice, ...],
) -> FrozenHistoryView:
    """Detach certified captures from mutable buffers and scope reads by consumer.

    Declarations are grouped by the *consumer* id; a staged requirement's owner_id
    identifies its producer and must not be used as reader authority. The caller
    must certify observation coverage, source-age gaps, and eviction before freeze.
    """
    if type(barrier) is not CycleInputBarrier or not isinstance(declarations, Mapping):
        raise TypeError("History view needs a barrier and consumer declarations")
    CycleInputBarrier.__post_init__(barrier)
    if type(captures) is not tuple:
        raise TypeError("History captures must be an immutable tuple")
    by_id: dict[str, StagedHistoryViewRequirement] = {}
    consumers: dict[str, tuple[str, ...]] = {}
    for consumer_id, staged in declarations.items():
        if type(consumer_id) is not str or not consumer_id:
            raise ValueError("History consumer id must be nonempty")
        if type(staged) is not tuple:
            raise TypeError("History declarations must be immutable tuples")
        ids: list[str] = []
        for item in staged:
            if type(item) is not StagedHistoryViewRequirement:
                raise TypeError("History view needs staged requirements")
            requirement = item.requirement
            requirement.__post_init__()
            requirement_id = requirement.requirement_id
            if requirement_id in by_id:
                raise ValueError("History requirement id must be unique across consumers")
            by_id[requirement_id] = item
            ids.append(requirement_id)
        consumers[consumer_id] = tuple(ids)
    captured: dict[str, tuple[HouseFact, ...] | None] = {}
    for capture in captures:
        if type(capture) is not CertifiedHistorySlice:
            raise TypeError("History view needs certified slices")
        CertifiedHistorySlice.__post_init__(capture)
        requirement_id = capture.requirement_id
        if requirement_id not in by_id:
            raise ValueError("History capture was not declared")
        if requirement_id in captured:
            raise ValueError("History capture repeats a requirement")
        requirement = by_id[requirement_id].requirement
        stream = requirement.stream
        previous: tuple[int, int] | None = None
        previous_when = None
        facts: list[HouseFact] = []
        start_record_present = False
        prestart_count = 0
        numerator, denominator = Decimal(
            canonical_json_bytes(requirement.horizon.seconds).decode("ascii")
        ).as_integer_ratio()
        barrier_datetime = parse_instant(barrier.when)
        for record in capture.records:
            fact, order = record.fact, record.order
            if type(stream) is StateBufferStream:
                if state_identity_key(fact.fact_type, fact.where) != stream.key:
                    raise ValueError("State history capture has a different stream")
            else:
                assert type(stream) is EventBufferStream
                if fact.fact_type != stream.fact_type or fact.where != stream.where:
                    raise ValueError("Event history capture has a different stream")
            position = (order.cycle_id, order.ordinal)
            if previous is not None and position <= previous:
                raise ValueError("History capture order must increase")
            previous = position
            if previous_when is not None and fact.when < previous_when:
                raise ValueError("History capture instants must not regress")
            previous_when = fact.when
            if fact.when > barrier.when or order.cycle_id > barrier.cycle_id:
                raise ValueError("History capture includes a fact after the barrier")
            if order.cycle_id == barrier.cycle_id:
                if fact.when != barrier.when or order.ordinal > barrier.max_append_ordinal:
                    raise ValueError("History capture crosses the intake ordinal")
            age = barrier_datetime - parse_instant(fact.when)
            age_microseconds = (age.days * 86_400 + age.seconds) * 1_000_000 + age.microseconds
            before_or_at_start = age_microseconds * denominator >= numerator * 1_000_000
            if type(stream) is EventBufferStream and before_or_at_start:
                raise ValueError("Event history capture is outside its open-start window")
            if before_or_at_start:
                start_record_present = True
                if age_microseconds * denominator > numerator * 1_000_000:
                    prestart_count += 1
            facts.append(fact)
        if capture.complete and type(stream) is StateBufferStream:
            if not start_record_present:
                raise ValueError("Complete state timeline needs an at-or-before-start record")
            if prestart_count > 1:
                raise ValueError("State timeline includes extra predecessors")
        captured[requirement_id] = tuple(facts) if capture.complete else None
    if set(captured) != set(by_id):
        raise ValueError("Every staged history requirement needs a capture")
    readers: dict[str, FrozenHistoryReader] = {}
    for consumer_id, declared_ids in consumers.items():
        reader = object.__new__(FrozenHistoryReader)
        object.__setattr__(reader, "requirement_ids", frozenset(declared_ids))
        object.__setattr__(
            reader, "_slices", MappingProxyType({i: captured[i] for i in declared_ids})
        )
        readers[consumer_id] = reader
    view = object.__new__(FrozenHistoryView)
    object.__setattr__(view, "barrier", barrier)
    object.__setattr__(view, "requirement_ids", frozenset(by_id))
    object.__setattr__(view, "_readers", MappingProxyType(readers))
    return view
