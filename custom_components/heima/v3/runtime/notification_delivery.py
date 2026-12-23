"""Layer-6 notification pair admission and outbox delivery decisions."""

import logging
from collections import Counter, OrderedDict
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.configuration_reconciliation import ConfigurationReconciliationOccurrence
from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant
from ..contracts.operational_event import OperationalEventValue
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
    occurrence: RuntimeHealthOccurrence | ConfigurationReconciliationOccurrence
    kind: str
    delivery: PendingNotification
    admitted: bool = False
    admitted_cycle_id: int | None = None
    attempted: bool = False
    inflight: bool = False
    committed: bool = False
    transition_counted: bool = False


@dataclass(frozen=True, slots=True)
class ReadyNotification:
    notification_kind: str
    operation_id: str
    fact: HouseFact | None
    order: tuple[str, int, int]
    phase: Literal["ready", "delivered"] = "ready"


@dataclass(frozen=True, slots=True)
class DeliveryAttempt:
    channel: str | None
    reached: frozenset[str]


@dataclass(slots=True)
class _RetryState:
    record: ReadyNotification
    reached: frozenset[str] = frozenset()
    failures: int = 0
    fallback_only: bool = False
    ready: bool = True


class NotificationDelivery:
    """Own pair state and transitions through typed asynchronous ports."""

    def __init__(
        self,
        *,
        manifest_active: Callable[[], bool],
        deliver: Callable[[HouseFact, str, str, frozenset[str], bool], Awaitable[DeliveryAttempt]],
        read_ready: Callable[
            [str | None, tuple[str, ...] | None, bool], Awaitable[tuple[ReadyNotification, ...]]
        ],
        read_phases: Callable[[str, tuple[str, ...]], Awaitable[Mapping[str, str]]],
        transition: Callable[
            [str, str, Literal["delivered", "retired"], EvidenceInstant], Awaitable[bool]
        ],
        current_instant: Callable[[], EvidenceInstant],
        schedule: Callable[[Awaitable[None]], None],
        arm_retry: Callable[[str, str, int, Callable[[], None]], bool] | None = None,
        cancel_retry: Callable[[str, str], None] | None = None,
    ) -> None:
        self._manifest_active = manifest_active
        self._deliver_item = deliver
        self._read_ready = read_ready
        self._read_phases = read_phases
        self._transition = transition
        self._current_instant = current_instant
        self._schedule = schedule
        self._arm_retry = arm_retry
        self._cancel_retry = cancel_retry or (lambda _kind, _operation_id: None)
        self._retries: dict[tuple[str, str], _RetryState] = {}
        self._pairs: OrderedDict[str, _Pair] = OrderedDict()
        self._seen: dict[tuple[str, str], bytes] = {}
        self._records: dict[tuple[str, str], PendingNotification] = {}
        self._request_cycle: Callable[[], None] | None = None
        self._counters: Counter[str] = Counter()

    @property
    def diagnostics(self) -> Mapping[str, int]:
        return dict(self._counters)

    def close(self) -> None:
        for state in self._retries.values():
            state.ready = False
        self._retries.clear()

    def attach_cycle(self, request_cycle: Callable[[], None]) -> None:
        self._request_cycle = request_cycle
        if self._pairs:
            request_cycle()

    @staticmethod
    def _later_delivery_supersedes(record: ReadyNotification, later: ReadyNotification) -> bool:
        if later.phase != "delivered":
            return False
        if later.notification_kind not in NOTIFICATION_KINDS:
            return False
        if later.fact is None:
            return False
        if record.fact is None:
            return False
        if notification_item_tag(later.notification_kind, later.fact) != notification_item_tag(
            record.notification_kind, record.fact
        ):
            return False
        return later.order > record.order

    def on_runtime_health(self, occurrence: RuntimeHealthOccurrence) -> None:
        self._on_occurrence(SYSTEM_HEALTH.notification_kind, occurrence)

    def on_configuration_reconciliation(
        self, occurrence: ConfigurationReconciliationOccurrence
    ) -> PendingNotification | None:
        return self._on_occurrence("configuration.reconciled", occurrence)

    def _on_occurrence(
        self, kind: str, occurrence: RuntimeHealthOccurrence | ConfigurationReconciliationOccurrence
    ) -> PendingNotification | None:
        descriptor = NOTIFICATION_KINDS[kind]
        try:
            fact = descriptor.core_adapter(occurrence, None)
            payload = canonical_json_bytes(occurrence)
        except AttributeError, TypeError, ValueError:
            _LOGGER.warning("Heima V3 invalid %s occurrence", kind)
            self._counters[f"{kind}.invalid"] += 1
            return None
        key = (kind, occurrence.operation_id)
        previous = self._seen.get(key)
        if previous is not None:
            if previous != payload:
                _LOGGER.warning("Heima V3 conflicting %s operation", kind)
                self._counters[f"{kind}.conflict"] += 1
                raise ValueError("Notification operation id has conflicting content")
            return self._records[key]
        terminal: Literal["retired"] | None = (
            None
            if cast(OperationalEventValue, fact.value).context["phase"]
            in descriptor.delivered_phases
            else "retired"
        )
        pair = _Pair(occurrence, kind, PendingNotification(occurrence.operation_id, terminal))
        self._seen[key] = payload
        self._records[key] = pair.delivery
        self._pairs[occurrence.operation_id] = pair
        if not self._manifest_active() and terminal is None:
            pair.inflight = True
            self._schedule(self._deliver_memory(pair))
        elif self._request_cycle is not None:
            self._request_cycle()
        return pair.delivery

    def admit_pending(
        self,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        ingress: Callable[[str], EventCycleIngress],
    ) -> None:
        for pair in tuple(self._pairs.values()):
            descriptor = NOTIFICATION_KINDS[pair.kind]
            occurred_at = descriptor.core_adapter(pair.occurrence, None).when
            if pair.admitted:
                continue
            if pair.inflight:
                continue
            if occurred_at > cycle.when:
                continue
            assigned = coordinator.normalize_ingress_instant(cycle, occurred_at)
            if not ingress(descriptor.claim_owner_id).admit(
                descriptor.core_adapter(pair.occurrence, assigned), notification=pair.delivery
            ):
                raise RuntimeError(f"Declared {pair.kind} event was not admitted")
            pair.admitted = True
            pair.admitted_cycle_id = cycle.cycle_id
            self._counters[f"{pair.kind}.facts_appended"] += 1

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
                self._schedule(self._deliver_memory(pair))

    async def rebuild_ready(self) -> None:
        try:
            records = await self._read_ready(None, None, True)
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
            if record.phase == "delivered":
                continue
            if any(self._later_delivery_supersedes(record, later) for later in records):
                await self._retire_record(record)
                continue
            await self._deliver_record(record)

    async def after_batch_committed(self, cycle_id: int) -> None:
        """Read durable phase, so overflowed pairs never reach the channel."""
        operation_ids = tuple(
            operation_id
            for operation_id, pair in self._pairs.items()
            if pair.admitted_cycle_id == cycle_id
        )
        if not operation_ids:
            return
        phases: dict[str, str] = {}
        ready: dict[str, ReadyNotification] = {}
        try:
            for kind in {
                pair.kind for pair in self._pairs.values() if pair.admitted_cycle_id == cycle_id
            }:
                ids = tuple(
                    operation_id
                    for operation_id, pair in self._pairs.items()
                    if pair.kind == kind
                    if pair.admitted_cycle_id == cycle_id
                )
                phases.update(await self._read_phases(kind, ids))
                ready.update(
                    {row.operation_id: row for row in await self._read_ready(kind, ids, False)}
                )
        except Exception:
            _LOGGER.exception("Heima V3 notification outbox read failed")
            return
        for operation_id, pair in tuple(self._pairs.items()):
            if pair.admitted_cycle_id != cycle_id:
                continue
            phase = phases.get(operation_id)
            if phase == "ready":
                pair.committed = True
                if pair.inflight:
                    continue
                if pair.delivery.memory_delivered:
                    try:
                        if await self._transition(
                            pair.kind,
                            operation_id,
                            "delivered",
                            self._current_instant(),
                        ):
                            self._counters[f"{pair.kind}.records_delivered"] += 1
                    except Exception:
                        _LOGGER.exception("Heima V3 system.health delivery transition failed")
                    del self._pairs[operation_id]
                    continue
                record = ready.get(operation_id)
                if record is not None:
                    await self._deliver_record(record)
                del self._pairs[operation_id]
            elif phase is not None:
                if phase == "retired":
                    self._counters[f"{pair.kind}.records_retired.audit_only"] += 1
                elif phase == "delivered" and not pair.transition_counted:
                    self._counters[f"{pair.kind}.records_delivered"] += 1
                del self._pairs[operation_id]
            else:
                del self._pairs[operation_id]

    async def _deliver_record(self, record: ReadyNotification) -> None:
        if record.fact is None:
            self._counters[f"{record.notification_kind}.missing_fact"] += 1
            _LOGGER.warning(
                "Heima V3 ready notification has no audit fact: %s", record.operation_id
            )
            return
        key = (record.notification_kind, record.operation_id)
        state = self._retries.setdefault(key, _RetryState(record))
        await self._attempt_record(state)

    async def _attempt_record(self, state: _RetryState) -> None:
        if not state.ready:
            return
        record = state.record
        assert record.fact is not None
        kind, operation_id = record.notification_kind, record.operation_id
        attempt = await self._call_delivery(record.fact, kind, state.reached, state.fallback_only)
        state.reached = attempt.reached
        if not state.ready:
            return
        if attempt.channel in ("notify", "persistent_notification"):
            state.ready = False
            self._retries.pop((kind, operation_id), None)
            await self._accept_delivery(kind, operation_id, None, record.order, attempt.channel)
            return
        if attempt.channel == "failed_fallback":
            state.fallback_only = True
            delay = 1800
            self._counters[f"{kind}.failed_fallbacks"] += 1
        elif state.failures < 3:
            delay = (30, 120, 600)[state.failures]
            state.failures += 1
            self._counters[f"{kind}.failed_deliveries"] += 1
        else:
            state.fallback_only = True
            self._counters[f"{kind}.fallbacks_after_last_retry"] += 1
            await self._attempt_record(state)
            return
        if self._arm_retry is None:
            return

        def callback() -> None:
            if not state.ready:
                return
            self._counters[f"{kind}.retry_attempts"] += 1
            if state.fallback_only:
                self._counters[f"{kind}.fallback_retries"] += 1
            self._schedule(self._attempt_record(state))

        if self._arm_retry(kind, operation_id, delay, callback):
            self._counters[f"{kind}.retries_armed"] += 1
        else:
            self._counters[f"{kind}.unrepresentable_dues"] += 1

    async def _deliver_memory(self, pair: _Pair) -> None:
        if pair.attempted:
            return
        pair.attempted = True
        pair.inflight = True
        self._counters[f"{pair.kind}.deliveries_from_memory"] += 1
        _LOGGER.warning("Heima V3 %s delivery before fact commit", pair.kind)
        try:
            await self._deliver_fact(
                NOTIFICATION_KINDS[pair.kind].core_adapter(pair.occurrence, None),
                pair.kind,
                pair.occurrence.operation_id,
                pair,
            )
        finally:
            pair.inflight = False
            if pair.committed and pair.admitted_cycle_id is not None:
                await self.after_batch_committed(pair.admitted_cycle_id)
            if self._request_cycle is not None:
                self._request_cycle()

    async def _deliver_fact(
        self, fact: HouseFact, kind: str, operation_id: str, pair: _Pair | None
    ) -> None:
        attempt = await self._call_delivery(fact, kind, frozenset(), False)
        if attempt.channel is None:
            self._counters[f"{kind}.failed_deliveries"] += 1
            return
        if attempt.channel == "failed_fallback":
            self._counters[f"{kind}.failed_fallbacks"] += 1
            return
        await self._accept_delivery(kind, operation_id, pair, None, attempt.channel)

    async def _call_delivery(
        self, fact: HouseFact, kind: str, reached: frozenset[str], fallback_only: bool
    ) -> DeliveryAttempt:
        try:
            return await self._deliver_item(
                fact,
                notification_item_tag(kind, fact),
                notification_item_address(kind, fact),
                reached,
                fallback_only,
            )
        except Exception:
            _LOGGER.exception("Heima V3 notification delivery failed")
            return DeliveryAttempt(None, reached)

    async def _accept_delivery(
        self,
        kind: str,
        operation_id: str,
        pair: _Pair | None,
        order: tuple[str, int, int] | None,
        channel: str,
    ) -> None:
        self._counters[
            f"{kind}.{'fallback_deliveries' if channel == 'persistent_notification' else 'notify_deliveries'}"
        ] += 1
        if pair is not None:
            pair.delivery.mark_memory_delivered()
        if pair is not None and not pair.committed:
            await self._retire_earlier(kind, operation_id, None)
            return
        try:
            if await self._transition(kind, operation_id, "delivered", self._current_instant()):
                self._counters[f"{kind}.records_delivered"] += 1
                if pair is not None:
                    pair.transition_counted = True
                await self._retire_earlier(kind, operation_id, order)
        except Exception:
            _LOGGER.exception("Heima V3 system.health delivery transition failed")

    async def _retire_earlier(
        self, kind: str, operation_id: str, order: tuple[str, int, int] | None
    ) -> None:
        self._cancel_superseded_retries(kind, operation_id, order)
        try:
            records = await self._read_ready(kind, None, False)
        except Exception:
            _LOGGER.exception("Heima V3 notification retirement read failed")
            return
        current = next(
            (
                record
                for record in records
                if (record.notification_kind, record.operation_id) == (kind, operation_id)
            ),
            None,
        )
        tag = notification_item_tag(kind) if NOTIFICATION_KINDS[kind].tag_without_fact else None
        if current is not None:
            if current.fact is not None:
                tag = notification_item_tag(kind, current.fact)
        for record in records:
            if record.phase != "ready":
                continue
            if record.notification_kind not in NOTIFICATION_KINDS:
                continue
            if (record.notification_kind, record.operation_id) == (kind, operation_id):
                continue
            if record.fact is None:
                continue
            if notification_item_tag(record.notification_kind, record.fact) != tag:
                continue
            if order is not None and record.order >= order:
                continue
            await self._retire_record(record)

    def _cancel_superseded_retries(
        self, kind: str, operation_id: str, order: tuple[str, int, int] | None
    ) -> None:
        current = self._retries.get((kind, operation_id))
        tag = notification_item_tag(kind) if NOTIFICATION_KINDS[kind].tag_without_fact else None
        if current is not None:
            if current.record.fact is not None:
                tag = notification_item_tag(kind, current.record.fact)
        for key, state in tuple(self._retries.items()):
            if key == (kind, operation_id):
                continue
            if state.record.fact is None:
                continue
            if notification_item_tag(key[0], state.record.fact) != tag:
                continue
            if order is not None and state.record.order >= order:
                continue
            state.ready = False
            self._retries.pop(key, None)
            self._cancel_retry(*key)

    async def _retire_record(self, record: ReadyNotification) -> None:
        key = (record.notification_kind, record.operation_id)
        state = self._retries.get(key)
        if state is not None:
            state.ready = False
            self._retries.pop(key, None)
        self._cancel_retry(*key)
        try:
            changed = await self._transition(*key, "retired", self._current_instant())
            if changed:
                self._counters[
                    f"{record.notification_kind}.records_retired.superseded_by_later_phase"
                ] += 1
        except Exception:
            self._counters[f"{record.notification_kind}.failed_retirements"] += 1
            _LOGGER.exception("Heima V3 superseded notification retirement failed")
