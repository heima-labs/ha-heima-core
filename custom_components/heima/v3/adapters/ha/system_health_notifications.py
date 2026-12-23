"""Home Assistant fallback channel for Layer-6 notifications."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any, Literal

from ...contracts.deadlines import Unrepresentable, derive_instant
from ...contracts.house_facts import HouseFact
from ...contracts.instants import EvidenceInstant
from ...contracts.operational_event import OperationalEventValue
from ...contracts.timing import AtJob, Window
from ...runtime.event_cycle_ingress import EventCycleIngress
from ...runtime.layer6_recipient_staging import NotificationRecipient
from ...runtime.notification_delivery import (
    DeliveryAttempt,
    NotificationDelivery,
    ReadyNotification,
)
from ...runtime.room_staging import Room
from ...runtime.state_acceptance import StateAcceptanceCoordinator, StateCycleContext
from ...runtime.system_health_notification import NOTIFICATION_KINDS
from ...runtime.timing import AtJobScheduler, MonotonicTimer
from ...storage.notification_outbox_port import NotificationOutboxPort
from ...storage.writer_host import SQLiteWriterHost
from .clock_source import SystemClockSource
from .monotonic_timer import AsyncioMonotonicTimer
from .room_effective_names import room_effective_names

_RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"
_CORE_KEY = "notification.fallback.administrators"
_LOGGER = logging.getLogger(__name__)
_OWNER = "layer6.notification_delivery"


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


def load_notification_templates() -> Mapping[str, Mapping[str, str]]:
    """Load delivery templates in an executor before HA delivery begins."""
    return {
        locale: json.loads((_RESOURCE_DIR / f"{locale}.json").read_text())
        for locale in ("en", "it")
    }


def render_system_health(
    fact: HouseFact, locale: str, resources: Mapping[str, Mapping[str, str]]
) -> tuple[str, str]:
    value = fact.value
    if not isinstance(value, OperationalEventValue) or fact.fact_type != "system.health":
        raise ValueError("Unsupported notification fact")
    context = value.context
    phase = context["phase"]
    prefix = f"notification.system.health.v{value.context_version}.{phase}"
    english = resources["en"]
    selected = resources.get(locale, english)

    def label(key: str) -> str:
        return selected.get(key, english[key])

    title = label(prefix + ".title")
    message = label(prefix + ".message")
    if phase == "error_opened":
        causes = json.loads(str(context["causes"]))
        cause_labels = [label("notification.system.health.cause." + cause) for cause in causes]
        message = message.format(causes=", ".join(cause_labels))
    return title, message


def render_configuration_reconciliation(
    fact: HouseFact,
    locale: str,
    resources: Mapping[str, Mapping[str, str]],
    room_names: Mapping[str, str],
) -> tuple[str, str]:
    value = fact.value
    assert isinstance(value, OperationalEventValue)
    context = value.context
    english = resources["en"]
    selected = resources.get(locale, english)

    def label(key: str) -> str:
        return selected.get(key, english.get(key, key))

    base = f"notification.configuration.reconciled.v{value.context_version}."
    title = label(base + "title")
    prefix = label(base + "message")
    entries = json.loads(str(context["changes"]))
    parts: list[str] = []
    for index, item in enumerate(entries):
        kind = str(item["object_kind"])
        room = item["room_id"]
        room_name = room_names.get(room, room) if room is not None else ""
        count = int(item["count"])
        plural = "one" if count == 1 else "other"
        location = "room" if room is not None else "house"
        phrase_key = f"{base}entry.{kind}.{item['change']}.{location}.{plural}"
        phrase = selected.get(phrase_key, english.get(phrase_key))
        if phrase is None:
            phrase = label(f"{base}entry.generic.{item['change']}.{location}.{plural}")
        part = phrase.format(count=count, room=room_name, kind=kind)
        remaining = sum(int(entry["count"]) for entry in entries[index + 1 :])
        candidate = "; ".join([*parts, part])
        tail = (
            f"; {label(base + 'more.' + ('one' if remaining == 1 else 'other')).format(count=remaining)}"
            if remaining
            else ""
        )
        if len((prefix + candidate + tail).encode("utf-8")) > 600:
            omitted = sum(int(entry["count"]) for entry in entries[index:])
            parts.append(
                label(base + "more." + ("one" if omitted == 1 else "other")).format(count=omitted)
            )
            break
        parts.append(part)
    return title, prefix + "; ".join(parts)


class HASystemHealthNotifications:
    """Bind Layer-6 notification decisions to HA and the SQLite writer."""

    @property
    def pending_jobs(self) -> tuple[AtJob, ...]:
        return () if self._scheduler is None else self._scheduler.pending_jobs

    def __init__(
        self,
        hass: Any,
        host: SQLiteWriterHost | None,
        clock: Any,
        texts: Mapping[str, str],
        manifest_active: Callable[[], bool] = lambda: False,
        schedule: Callable[[Awaitable[None]], None] | None = None,
        active_recipients: Callable[[], tuple[NotificationRecipient, ...]] = tuple,
        templates: Mapping[str, Mapping[str, str]] | None = None,
        timer: MonotonicTimer | None = None,
        active_rooms: Callable[[], Mapping[str, Room]] = dict,
    ) -> None:
        self._hass = hass
        self._texts = texts
        self._active_recipients = active_recipients
        self._templates = templates or {}
        self._active_rooms = active_rooms
        self._scheduler: AtJobScheduler | None = (
            AtJobScheduler(timer) if timer is not None else None
        )
        outbox = NotificationOutboxPort(host) if host is not None else None

        async def read_ready(
            kind: str | None, operation_ids: tuple[str, ...] | None, include_delivered: bool
        ) -> tuple[ReadyNotification, ...]:
            if outbox is None:
                return ()
            records = await outbox.read_ready(kind, operation_ids, include_delivered)
            return tuple(
                ReadyNotification(
                    row.notification_kind, row.operation_id, row.fact, row.order, row.phase
                )
                for row in records
            )

        async def read_phases(kind: str, operation_ids: tuple[str, ...]) -> Mapping[str, str]:
            assert outbox is not None
            return await outbox.read_phases(kind, operation_ids)

        async def transition(
            kind: str,
            operation_id: str,
            phase: Literal["delivered", "retired"],
            when: EvidenceInstant,
        ) -> bool:
            assert outbox is not None
            return await outbox.transition(kind, operation_id, phase, when)

        def current_instant() -> EvidenceInstant:
            return clock.read_execution(SystemClockSource().sample().wall).cycle_instant

        def arm_retry(
            kind: str, operation_id: str, seconds: int, callback: Callable[[], None]
        ) -> bool:
            if self._scheduler is None:
                self._scheduler = AtJobScheduler(
                    AsyncioMonotonicTimer(getattr(hass, "loop", None) or asyncio.get_running_loop())
                )
            reading = clock.read_execution(SystemClockSource().sample().wall)
            due = derive_instant(reading.cycle_instant, Window(seconds))
            if isinstance(due, Unrepresentable):
                _LOGGER.warning("Heima V3 notification retry due is unrepresentable")
                return False
            job = AtJob(f"{kind}:{operation_id}", _OWNER, due, "retry", "elapsed")
            self._scheduler.register(job, reading, lambda _job: callback())
            return True

        def cancel_retry(kind: str, operation_id: str) -> None:
            if self._scheduler is not None:
                self._scheduler.cancel(_OWNER, f"{kind}:{operation_id}")

        def schedule_on_loop(work: Awaitable[None]) -> None:
            asyncio.ensure_future(work)

        self._delivery = NotificationDelivery(
            manifest_active=manifest_active,
            deliver=self._deliver,
            read_ready=read_ready,
            read_phases=read_phases,
            transition=transition,
            current_instant=current_instant,
            schedule=schedule or schedule_on_loop,
            arm_retry=arm_retry,
            cancel_retry=cancel_retry,
        )

    def close(self) -> None:
        self._delivery.close()
        if self._scheduler is not None:
            self._scheduler.cancel_all()

    @property
    def diagnostics(self) -> Mapping[str, int]:
        return self._delivery.diagnostics

    def attach_cycle(self, request_cycle: Callable[[], None]) -> None:
        self._delivery.attach_cycle(request_cycle)

    def on_runtime_health(self, occurrence: Any) -> None:
        self._delivery.on_runtime_health(occurrence)

    def on_configuration_reconciliation(self, occurrence: Any) -> Any:
        return self._delivery.on_configuration_reconciliation(occurrence)

    def admit_pending(
        self,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        ingress: Callable[[str], EventCycleIngress],
    ) -> None:
        self._delivery.admit_pending(cycle, coordinator, ingress)

    def on_batch_committed(self, cycle_id: int) -> None:
        self._delivery.on_batch_committed(cycle_id)

    def deliver_uncommitted(self) -> None:
        self._delivery.deliver_uncommitted()

    async def rebuild_ready(self) -> None:
        await self._delivery.rebuild_ready()

    async def after_batch_committed(self, cycle_id: int) -> None:
        await self._delivery.after_batch_committed(cycle_id)

    async def _deliver(
        self,
        fact: HouseFact,
        tag: str,
        address: str,
        reached: frozenset[str],
        fallback_only: bool,
    ) -> DeliveryAttempt:
        descriptor = NOTIFICATION_KINDS[fact.fact_type]
        recipients = tuple(
            recipient
            for recipient in self._active_recipients()
            if recipient.administrator
            and recipient.endpoints
            and "administrators" in descriptor.audiences
        )
        if not recipients or fallback_only:
            accepted = await self._fallback(tag, address)
            if accepted:
                self._fire_event(fact, "persistent_notification")
                return DeliveryAttempt("persistent_notification", reached)
            return DeliveryAttempt("failed_fallback", reached)

        locale = getattr(self._hass.config, "language", "en")
        renderers = {
            "system.health": lambda: render_system_health(fact, locale, self._templates),
            "configuration.reconciled": lambda: render_configuration_reconciliation(
                fact,
                locale,
                self._templates,
                room_effective_names(self._hass, self._active_rooms()),
            ),
        }
        title, message = renderers[descriptor.notification_kind]()
        newly_reached = set(reached)
        for recipient in recipients:
            if recipient.recipient_id in newly_reached:
                continue
            endpoint_reached = False
            for endpoint in recipient.endpoints:
                service = endpoint.service.removeprefix("notify.")
                data = {"tag": tag, "url": address}
                if service.startswith("mobile_app_"):
                    data["clickAction"] = address
                try:
                    await self._hass.services.async_call(
                        "notify",
                        service,
                        {"title": title, "message": message, "data": data},
                        blocking=True,
                        return_response=False,
                    )
                    endpoint_reached = True
                except Exception:
                    _LOGGER.warning("Heima V3 notify endpoint failed: %s", endpoint.service)
            if endpoint_reached:
                newly_reached.add(recipient.recipient_id)
        if any(recipient.recipient_id not in newly_reached for recipient in recipients):
            return DeliveryAttempt(None, frozenset(newly_reached))
        self._fire_event(fact, "notify")
        return DeliveryAttempt("notify", frozenset(newly_reached))

    def _fire_event(self, fact: HouseFact, channel: str) -> None:
        value = fact.value
        assert isinstance(value, OperationalEventValue)
        descriptor = NOTIFICATION_KINDS[fact.fact_type]
        bus = getattr(self._hass, "bus", None)
        if bus is not None:
            bus.async_fire(
                "heima_notification",
                {
                    "notification_kind": fact.fact_type,
                    "family": descriptor.default_family,
                    "audiences": sorted(descriptor.audiences),
                    "phase": value.context["phase"],
                    "operation_id": value.context["operation_id"],
                    "channel": channel,
                },
            )

    async def _fallback(self, tag: str, address: str) -> bool:
        locale = getattr(self._hass.config, "language", "en")
        core = self._texts.get(locale, self._texts["en"])
        message = f"{core}\n\n[{address}]({address})"
        try:
            await self._hass.services.async_call(
                "persistent_notification",
                "create",
                {"notification_id": tag, "message": message},
                blocking=True,
                return_response=False,
            )
        except Exception:
            return False
        return True
