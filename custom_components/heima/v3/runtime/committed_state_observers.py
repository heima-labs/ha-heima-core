"""Asynchronous, coalesced notification of exact committed state keys."""

import asyncio
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ..contracts.fact_state import (
    FactChangeFingerprint,
    FactIdentityKey,
    fact_change_fingerprint,
)
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from .state_acceptance import AcceptedStateTransition

_LOGGER = logging.getLogger(__name__)
_UNSEEN = object()


@dataclass(frozen=True, slots=True)
class CommittedStateSubscription:
    subscriber_id: str
    fact_key: FactIdentityKey


@dataclass(frozen=True, slots=True)
class CommittedStateChange:
    fact_key: FactIdentityKey
    fact: HouseFact | None
    cycle_when: EvidenceInstant


@dataclass(frozen=True, slots=True)
class CommittedStateObserverSlot:
    subscription: CommittedStateSubscription
    pending: bool
    last_delivered_cycle_when: EvidenceInstant | None
    failure_count: int


type CommittedStateDeclaration = tuple[
    CommittedStateSubscription, Callable[[CommittedStateChange], None]
]


@dataclass(slots=True)
class _Slot:
    subscription: CommittedStateSubscription
    callback: Callable[[CommittedStateChange], None]
    last: FactChangeFingerprint | None | object = _UNSEEN
    pending: CommittedStateChange | None = None
    scheduled: bool = False
    last_delivered_cycle_when: EvidenceInstant | None = None
    failure_count: int = 0


class CommittedStateObservers:
    """The cycle publishes once after completion; callbacks run on a later loop turn."""

    def __init__(self) -> None:
        self._slots: dict[str, _Slot] = {}

    @property
    def slots(self) -> tuple[CommittedStateObserverSlot, ...]:
        return tuple(
            CommittedStateObserverSlot(
                slot.subscription,
                slot.pending is not None,
                slot.last_delivered_cycle_when,
                slot.failure_count,
            )
            for slot in self._slots.values()
        )

    def redeclare(
        self,
        declarations: Iterable[CommittedStateDeclaration],
    ) -> None:
        """Replace the derived set at the caller's generation boundary."""
        next_slots: dict[str, _Slot] = {}
        for subscription, callback in declarations:
            if subscription.subscriber_id in next_slots:
                raise ValueError("Committed-state subscriber id is duplicated")
            existing = self._slots.get(subscription.subscriber_id)
            if existing is not None and existing.subscription.fact_key == subscription.fact_key:
                existing.callback = callback
                next_slots[subscription.subscriber_id] = existing
            else:
                next_slots[subscription.subscriber_id] = _Slot(subscription, callback)
        self._slots = next_slots

    def publish(
        self,
        cycle_when: EvidenceInstant,
        current: Callable[[FactIdentityKey], AcceptedStateTransition | None],
    ) -> None:
        """Snapshot latest committed values; delivery never runs in the cycle."""
        loop = asyncio.get_running_loop()
        for subscriber_id, slot in self._slots.items():
            transition = current(slot.subscription.fact_key)
            fact = None if transition is None else transition.fact
            fingerprint = None if fact is None else fact_change_fingerprint(fact)
            if slot.last is not _UNSEEN and slot.last == fingerprint:
                continue
            slot.last = fingerprint
            slot.pending = CommittedStateChange(slot.subscription.fact_key, fact, cycle_when)
            if not slot.scheduled:
                slot.scheduled = True
                loop.call_soon(self._deliver, subscriber_id, slot)

    def _deliver(self, subscriber_id: str, slot: _Slot) -> None:
        slot.scheduled = False
        if self._slots.get(subscriber_id) is not slot:
            return
        change = slot.pending
        slot.pending = None
        if change is None:
            return
        slot.last_delivered_cycle_when = change.cycle_when
        try:
            slot.callback(change)
        except Exception:
            slot.failure_count += 1
            _LOGGER.exception("Committed-state subscriber %s failed", subscriber_id)

    def close(self) -> None:
        self._slots.clear()
