"""Layer-6 notification pair admission and outbox delivery decisions."""

import logging
from collections import Counter, OrderedDict
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..contracts.runtime_health import RuntimeHealthOccurrence
from .event_cycle_ingress import EventCycleIngress
from .pending_facts import PendingNotification
from .state_acceptance import StateAcceptanceCoordinator, StateCycleContext
from .system_health_notification import (
    NOTIFICATION_KINDS,
    SYSTEM_HEALTH,
    notification_item_address,
    notification_item_tag,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class _Pair:
    occurrence: RuntimeHealthOccurrence
    delivery: PendingNotification
    admitted: bool = False
    admitted_cycle_id: int | None = None
    attempted: bool = False
    inflight: bool = False
    committed: bool = False


@dataclass(frozen=True, slots=True)
class ReadyNotification:
    notification_kind: str
    operation_id: str


class NotificationDelivery:
    """Own pair state and transitions through typed asynchronous ports."""

    def __init__(
        self,
        *,
        manifest_active: Callable[[], bool],
        deliver: Callable[[HouseFact, str, str], Awaitable[str | None]],
        read_ready: Callable[[], Awaitable[tuple[ReadyNotification, ...]]],
        read_fact: Callable[[str, str], Awaitable[HouseFact | None]],
        read_phases: Callable[[str, tuple[str, ...]], Awaitable[Mapping[str, str]]],
        transition: Callable[
            [str, str, Literal["delivered", "retired"], EvidenceInstant], Awaitable[bool]
        ],
        current_instant: Callable[[], EvidenceInstant],
        schedule: Callable[[Awaitable[None]], None],
    ) -> None:
        self._manifest_active = manifest_active
        self._deliver_item = deliver
        self._read_ready = read_ready
        self._read_fact = read_fact
        self._read_phases = read_phases
        self._transition = transition
        self._current_instant = current_instant
        self._schedule = schedule
        self._pairs: OrderedDict[str, _Pair] = OrderedDict()
        self._seen: dict[str, bytes] = {}
        self._request_cycle: Callable[[], None] | None = None
        self._counters: Counter[str] = Counter()

    @property
    def diagnostics(self) -> Mapping[str, int]:
        return dict(self._counters)

    def attach_cycle(self, request_cycle: Callable[[], None]) -> None:
        self._request_cycle = request_cycle
        if self._pairs:
            request_cycle()

    def on_runtime_health(self, occurrence: RuntimeHealthOccurrence) -> None:
        descriptor = NOTIFICATION_KINDS[SYSTEM_HEALTH.notification_kind]
        try:
            RuntimeHealthOccurrence.__post_init__(occurrence)
            descriptor.core_adapter(occurrence, None)
            payload = canonical_json_bytes(occurrence)
        except AttributeError, TypeError, ValueError:
            _LOGGER.warning("Heima V3 invalid system.health occurrence")
            self._counters["system.health.invalid"] += 1
            return
        previous = self._seen.get(occurrence.operation_id)
        if previous is not None:
            if previous != payload:
                _LOGGER.warning("Heima V3 conflicting system.health operation")
                self._counters["system.health.conflict"] += 1
                raise ValueError("System health operation id has conflicting content")
            return
        terminal: Literal["retired"] | None = (
            None if occurrence.phase in descriptor.delivered_phases else "retired"
        )
        pair = _Pair(occurrence, PendingNotification(occurrence.operation_id, terminal))
        self._seen[occurrence.operation_id] = payload
        self._pairs[occurrence.operation_id] = pair
        if not self._manifest_active() and terminal is None:
            pair.inflight = True
            self._schedule(self._deliver(pair, from_memory=True))
        elif self._request_cycle is not None:
            self._request_cycle()

    def admit_pending(
        self,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        ingress: EventCycleIngress,
    ) -> None:
        descriptor = NOTIFICATION_KINDS[SYSTEM_HEALTH.notification_kind]
        for pair in tuple(self._pairs.values()):
            if pair.admitted or pair.inflight or pair.occurrence.detected_at > cycle.when:
                continue
            assigned = coordinator.normalize_ingress_instant(cycle, pair.occurrence.detected_at)
            if not ingress.admit(
                descriptor.core_adapter(pair.occurrence, assigned), notification=pair.delivery
            ):
                raise RuntimeError("Declared system.health event was not admitted")
            pair.admitted = True
            pair.admitted_cycle_id = cycle.cycle_id
            self._counters["system.health.facts_appended"] += 1

    def on_batch_committed(self, cycle_id: int) -> None:
        self._schedule(self.after_batch_committed(cycle_id))

    def deliver_uncommitted(self) -> None:
        for pair in tuple(self._pairs.values()):
            if (
                pair.admitted
                and not pair.committed
                and not pair.attempted
                and pair.delivery.terminal_phase is None
            ):
                pair.inflight = True
                self._schedule(self._deliver(pair, from_memory=True))

    async def rebuild_ready(self) -> None:
        try:
            records = await self._read_ready()
        except Exception:
            _LOGGER.exception("Heima V3 notification outbox rebuild failed")
            return
        for record in records:
            if record.notification_kind not in NOTIFICATION_KINDS:
                self._counters["notification.unregistered_kind"] += 1
                _LOGGER.warning(
                    "Heima V3 ready notification has unregistered kind %s", record.notification_kind
                )
                continue
            await self._deliver_record(record)

    async def after_batch_committed(self, cycle_id: int) -> None:
        """Read durable phase, so overflowed pairs never reach the channel."""
        operation_ids = tuple(
            operation_id
            for operation_id, pair in self._pairs.items()
            if pair.admitted_cycle_id == cycle_id
        )
        try:
            phases = await self._read_phases(SYSTEM_HEALTH.notification_kind, operation_ids)
        except Exception:
            _LOGGER.exception("Heima V3 notification outbox read failed")
            return
        for operation_id, pair in tuple(self._pairs.items()):
            if pair.admitted_cycle_id != cycle_id:
                continue
            phase = phases.get(operation_id)
            if phase == "ready":
                pair.committed = True
                if pair.delivery.memory_delivered:
                    try:
                        if await self._transition(
                            SYSTEM_HEALTH.notification_kind,
                            operation_id,
                            "delivered",
                            self._current_instant(),
                        ):
                            self._counters["system.health.records_delivered"] += 1
                    except Exception:
                        _LOGGER.exception("Heima V3 system.health delivery transition failed")
                    del self._pairs[operation_id]
                    continue
                await self._deliver(pair, from_memory=False)
                del self._pairs[operation_id]
            elif phase is not None:
                if phase == "retired":
                    self._counters["system.health.records_retired.audit_only"] += 1
                elif phase == "delivered":
                    self._counters["system.health.records_delivered"] += 1
                del self._pairs[operation_id]
            else:
                del self._pairs[operation_id]

    async def _deliver_record(self, record: ReadyNotification) -> None:
        try:
            fact = await self._read_fact(record.notification_kind, record.operation_id)
        except Exception:
            _LOGGER.exception("Heima V3 notification audit fact read failed")
            self._counters[f"{record.notification_kind}.missing_fact"] += 1
            return
        if fact is None:
            _LOGGER.warning(
                "Heima V3 ready notification has no audit fact: %s", record.operation_id
            )
            self._counters[f"{record.notification_kind}.missing_fact"] += 1
            return
        await self._deliver_fact(fact, record.notification_kind, record.operation_id, None)

    async def _deliver(self, pair: _Pair, *, from_memory: bool) -> None:
        if pair.attempted:
            return
        pair.attempted = True
        pair.inflight = True
        if from_memory:
            self._counters["system.health.deliveries_from_memory"] += 1
            _LOGGER.warning("Heima V3 system.health delivery before fact commit")
        try:
            await self._deliver_fact(
                SYSTEM_HEALTH.core_adapter(pair.occurrence, None),
                SYSTEM_HEALTH.notification_kind,
                pair.occurrence.operation_id,
                pair if from_memory else None,
            )
        finally:
            pair.inflight = False
            if from_memory and self._request_cycle is not None:
                self._request_cycle()

    async def _deliver_fact(
        self, fact: HouseFact, kind: str, operation_id: str, pair: _Pair | None
    ) -> None:
        try:
            channel = await self._deliver_item(
                fact, notification_item_tag(kind), notification_item_address(kind)
            )
        except Exception:
            channel = None
            _LOGGER.exception("Heima V3 notification delivery failed")
        if channel is None:
            self._counters[f"{kind}.failed_deliveries"] += 1
            return
        if channel == "failed_fallback":
            self._counters[f"{kind}.failed_fallbacks"] += 1
            return
        self._counters[
            f"{kind}.{'fallback_deliveries' if channel == 'persistent_notification' else 'notify_deliveries'}"
        ] += 1
        if pair is not None and not pair.committed:
            pair.delivery.mark_memory_delivered()
            return
        try:
            if await self._transition(kind, operation_id, "delivered", self._current_instant()):
                self._counters[f"{kind}.records_delivered"] += 1
        except Exception:
            _LOGGER.exception("Heima V3 system.health delivery transition failed")
