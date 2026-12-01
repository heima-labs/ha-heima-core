"""Process-scoped system.health delivery through the HA fallback channel."""

import asyncio
import json
import logging
from collections import Counter, OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.runtime_health import RuntimeHealthOccurrence
from ...runtime.event_cycle_ingress import EventCycleIngress
from ...runtime.pending_facts import PendingNotification
from ...runtime.state_acceptance import StateAcceptanceCoordinator, StateCycleContext
from ...runtime.system_health_notification import SYSTEM_HEALTH_TAG, system_health_fact
from ...storage.sqlite_notification_outbox import (
    ReadyOutboxRecord,
    TransitionOutboxRecord,
    read_outbox_phases,
    read_ready_outbox,
)
from ...storage.writer_host import SQLiteWriterHost, TransactionResult
from .clock_source import SystemClockSource

_LOGGER = logging.getLogger(__name__)
_RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"
_CORE_KEY = "notification.fallback.administrators"
_ADDRESS = "/heima/system/health"


def load_notification_fallback_texts() -> Mapping[str, str]:
    """Load small per-locale resources outside the HA loop."""
    resources = {
        locale: json.loads((_RESOURCE_DIR / f"{locale}.json").read_text())
        for locale in ("en", "it")
    }
    return {
        locale: resource.get(_CORE_KEY, resources["en"][_CORE_KEY])
        for locale, resource in resources.items()
    }


@dataclass(slots=True)
class _Pair:
    occurrence: RuntimeHealthOccurrence
    delivery: PendingNotification
    admitted: bool = False
    admitted_cycle_id: int | None = None
    attempted: bool = False
    inflight: bool = False
    committed: bool = False


class HASystemHealthNotifications:
    """Retain pending pairs until cycle admission and own best-effort fallback delivery."""

    def __init__(
        self,
        hass: Any,
        host: SQLiteWriterHost,
        clock: Any,
        texts: Mapping[str, str],
    ) -> None:
        self._hass = hass
        self._host = host
        self._clock = clock
        self._texts = texts
        self._pairs: OrderedDict[str, _Pair] = OrderedDict()
        self._seen: dict[str, bytes] = {}
        self._request_cycle: Callable[[], None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._counters: Counter[str] = Counter()

    @property
    def diagnostics(self) -> Mapping[str, int]:
        return dict(self._counters)

    @property
    def memory_delivery_active(self) -> bool:
        return any(pair.inflight for pair in self._pairs.values())

    def attach_cycle(self, request_cycle: Callable[[], None]) -> None:
        self._request_cycle = request_cycle
        if self._pairs:
            request_cycle()

    def on_runtime_health(self, occurrence: RuntimeHealthOccurrence) -> None:
        try:
            RuntimeHealthOccurrence.__post_init__(occurrence)
            system_health_fact(occurrence)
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
        pair = _Pair(occurrence, PendingNotification(occurrence.operation_id))
        self._seen[occurrence.operation_id] = payload
        self._pairs[occurrence.operation_id] = pair
        if self._request_cycle is None and occurrence.phase in ("error_opened", "restored"):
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
        for pair in tuple(self._pairs.values()):
            if pair.admitted or pair.inflight or pair.occurrence.detected_at > cycle.when:
                continue
            assigned = coordinator.normalize_ingress_instant(cycle, pair.occurrence.detected_at)
            if not ingress.admit(
                system_health_fact(pair.occurrence, when=assigned), notification=pair.delivery
            ):
                raise RuntimeError("Declared system.health event was not admitted")
            pair.admitted = True
            pair.admitted_cycle_id = cycle.cycle_id
            self._counters["system.health.facts_appended"] += 1

    def on_batch_committed(self, cycle_id: int) -> None:
        self._schedule(self.after_batch_committed(cycle_id))

    def _schedule(self, coro: Any) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def finish_memory_deliveries(self) -> None:
        if self._tasks:
            await asyncio.gather(*tuple(self._tasks), return_exceptions=True)

    def deliver_uncommitted(self) -> None:
        for pair in tuple(self._pairs.values()):
            if (
                pair.admitted
                and not pair.committed
                and not pair.attempted
                and pair.occurrence.phase != "causes_changed"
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
            await self._deliver_record(record)

    async def after_batch_committed(self, cycle_id: int) -> None:
        """Read durable phase, so overflowed pairs never reach the channel."""
        try:
            phases = await self._read_phases(
                tuple(
                    operation_id
                    for operation_id, pair in self._pairs.items()
                    if pair.admitted_cycle_id == cycle_id
                )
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
                if pair.delivery.memory_delivered:
                    try:
                        if await self._transition(operation_id):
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
                # Stage-2 overflow discards the queued fact and its outbox pair.
                del self._pairs[operation_id]

    async def _read_phases(self, operation_ids: tuple[str, ...]) -> Mapping[str, str]:
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_read",
                lambda connection: TransactionResult(
                    read_outbox_phases(connection, operation_ids), False
                ),
                write_pending=False,
                retry_failed=True,
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("Notification outbox read failed") from completion.error
            assert completion.value is not None
            return completion.value

    async def _read_ready(self) -> tuple[ReadyOutboxRecord, ...]:
        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_read",
                lambda connection: TransactionResult(read_ready_outbox(connection), False),
                write_pending=False,
                retry_failed=True,
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=False)
            if completion.error is not None:
                raise RuntimeError("Notification outbox read failed") from completion.error
            assert completion.value is not None
            return completion.value

    async def _deliver_record(self, record: ReadyOutboxRecord) -> None:
        if record.notification_kind != "system.health":
            return
        await self._fallback(record.operation_id, None)

    async def _deliver(self, pair: _Pair, *, from_memory: bool) -> None:
        if pair.attempted:
            return
        pair.attempted = True
        pair.inflight = True
        if from_memory:
            self._counters["system.health.deliveries_from_memory"] += 1
            _LOGGER.warning("Heima V3 system.health fallback delivery before fact commit")
        try:
            await self._fallback(pair.occurrence.operation_id, pair if from_memory else None)
        finally:
            pair.inflight = False
            if from_memory and self._request_cycle is not None:
                self._request_cycle()

    async def _fallback(self, operation_id: str, pair: _Pair | None) -> None:
        locale = getattr(self._hass.config, "language", "en")
        core = self._texts.get(locale, self._texts["en"])
        message = f"{core}\n\n[{_ADDRESS}]({_ADDRESS})"
        try:
            await self._hass.services.async_call(
                "persistent_notification",
                "create",
                {"notification_id": SYSTEM_HEALTH_TAG, "message": message},
                blocking=True,
                return_response=False,
            )
        except Exception:
            self._counters["system.health.failed_fallbacks"] += 1
            _LOGGER.exception("Heima V3 system.health fallback failed")
            return
        self._counters["system.health.fallback_deliveries"] += 1
        if pair is not None and not pair.committed:
            pair.delivery.mark_memory_delivered()
            return
        try:
            if await self._transition(operation_id):
                self._counters["system.health.records_delivered"] += 1
        except Exception:
            _LOGGER.exception("Heima V3 system.health delivery transition failed")

    async def _transition(self, operation_id: str) -> bool:
        when = self._clock.read_execution(SystemClockSource().sample().wall).cycle_instant
        transition = TransitionOutboxRecord("system.health", operation_id, "delivered", when)

        def write(connection: Any) -> TransactionResult[bool]:
            changed = transition(connection)
            return TransactionResult(changed, changed)

        async with self._host.exclusive():
            attempt = self._host.dispatch(
                "notification_outbox",
                write,
                write_pending=True,
                retry_failed=True,
            )
            completion = await self._host.wait(attempt)
            self._host.settle(attempt, completion, retained=completion.error is not None)
            if completion.error is not None:
                raise RuntimeError("Notification transition failed") from completion.error
            assert completion.value is not None
            return completion.value
