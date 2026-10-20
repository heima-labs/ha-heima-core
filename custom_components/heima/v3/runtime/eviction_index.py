"""Bounded reference indexes for serialized retry admission; no payload ownership."""

from collections import OrderedDict
from collections.abc import Iterator
from heapq import heappop, heappush, merge
from itertools import chain

from ..contracts.fact_state import FactIdentityKey
from .pending_facts import PreparedPendingFact
from .state_acceptance import AppendOrder


def _position(order: AppendOrder) -> tuple[int, int]:
    return order.cycle_id, order.ordinal


class _OrderHeap:
    """Indexed minimum heap: eager arbitrary deletion, no stale-entry backlog.

    ordered() explores only the requested prefix without changing this heap.
    Admission planning must finish before the single owner mutates any index.
    """

    def __init__(self) -> None:
        self._orders: list[AppendOrder] = []
        self._positions: dict[AppendOrder, int] = {}

    def _swap(self, left: int, right: int) -> None:
        self._orders[left], self._orders[right] = self._orders[right], self._orders[left]
        self._positions[self._orders[left]] = left
        self._positions[self._orders[right]] = right

    def _repair(self, index: int) -> None:
        while index:
            parent = (index - 1) // 2
            if _position(self._orders[parent]) <= _position(self._orders[index]):
                break
            self._swap(parent, index)
            index = parent
        size = len(self._orders)
        while 2 * index + 1 < size:
            child = 2 * index + 1
            right = child + 1
            if right < size:
                if _position(self._orders[right]) < _position(self._orders[child]):
                    child = right
            if _position(self._orders[index]) <= _position(self._orders[child]):
                break
            self._swap(index, child)
            index = child

    def add(self, order: AppendOrder) -> None:
        self._positions[order] = len(self._orders)
        self._orders.append(order)
        self._repair(len(self._orders) - 1)

    def discard(self, order: AppendOrder) -> None:
        index = self._positions.pop(order, None)
        if index is None:
            return
        last = self._orders.pop()
        if index < len(self._orders):
            self._orders[index] = last
            self._positions[last] = index
            self._repair(index)

    def ordered(self) -> Iterator[AppendOrder]:
        if not self._orders:
            return
        frontier = [(*_position(self._orders[0]), 0)]
        while frontier:
            _, _, index = heappop(frontier)
            yield self._orders[index]
            for child in (2 * index + 1, 2 * index + 2):
                if child < len(self._orders):
                    heappush(frontier, (*_position(self._orders[child]), child))


class FactEvictionIndex:
    """Only retained order/key refs; heap membership is exactly superseded states."""

    def __init__(self) -> None:
        self._latest: dict[FactIdentityKey, AppendOrder] = {}
        self._superseded = _OrderHeap()
        self._events: OrderedDict[AppendOrder, None] = OrderedDict()

    def add(self, item: PreparedPendingFact) -> None:
        candidate = item.candidate
        if candidate.kind == "event":
            self._events[candidate.order] = None
            return
        assert candidate.state_key is not None
        previous = self._latest.get(candidate.state_key)
        if previous is not None:
            self._superseded.add(previous)
        self._latest[candidate.state_key] = candidate.order

    def remove(self, item: PreparedPendingFact) -> None:
        candidate = item.candidate
        if candidate.kind == "event":
            del self._events[candidate.order]
            return
        assert candidate.state_key is not None
        if self._latest.get(candidate.state_key) == candidate.order:
            del self._latest[candidate.state_key]
        else:
            self._superseded.discard(candidate.order)

    def superseded(self, incoming: PreparedPendingFact, include: bool) -> Iterator[AppendOrder]:
        previous = None
        if include:
            if incoming.candidate.kind == "state":
                assert incoming.candidate.state_key is not None
                previous = self._latest.get(incoming.candidate.state_key)
        addition = () if previous is None else (previous,)
        return merge(self._superseded.ordered(), addition, key=_position)

    def events(self, incoming: PreparedPendingFact, include: bool) -> Iterator[AppendOrder]:
        addition: tuple[AppendOrder, ...] = ()
        if include:
            if incoming.candidate.kind == "event":
                addition = (incoming.candidate.order,)
        return chain(self._events, addition)

    def superseded_existing(self) -> Iterator[AppendOrder]:
        """Pressure from non-fact metadata still evicts existing states first."""
        return self._superseded.ordered()

    def events_existing(self) -> Iterator[AppendOrder]:
        return iter(self._events)
