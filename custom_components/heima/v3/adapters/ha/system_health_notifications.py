"""Home Assistant fallback channel for Layer-6 notifications."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any, Literal

from ...contracts.house_facts import HouseFact
from ...contracts.instants import EvidenceInstant
from ...contracts.operational_event import OperationalEventValue
from ...runtime.layer6_recipient_staging import NotificationRecipient
from ...runtime.notification_delivery import NotificationDelivery, ReadyNotification
from ...storage.notification_outbox_port import NotificationOutboxPort
from ...storage.writer_host import SQLiteWriterHost
from .clock_source import SystemClockSource

_RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"
_CORE_KEY = "notification.fallback.administrators"
_LOGGER = logging.getLogger(__name__)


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


class HASystemHealthNotifications:
    """Bind Layer-6 notification decisions to HA and the SQLite writer."""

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
    ) -> None:
        self._hass = hass
        self._texts = texts
        self._active_recipients = active_recipients
        self._templates = templates or {}
        outbox = NotificationOutboxPort(host) if host is not None else None

        async def read_ready() -> tuple[ReadyNotification, ...]:
            assert outbox is not None
            records = await outbox.read_ready()
            return tuple(
                ReadyNotification(row.notification_kind, row.operation_id) for row in records
            )

        async def read_phases(kind: str, operation_ids: tuple[str, ...]) -> Mapping[str, str]:
            assert outbox is not None
            return await outbox.read_phases(kind, operation_ids)

        async def read_fact(kind: str, operation_id: str) -> HouseFact | None:
            assert outbox is not None
            return await outbox.read_fact(kind, operation_id)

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

        def schedule_on_loop(work: Awaitable[None]) -> None:
            asyncio.ensure_future(work)

        self._delivery = NotificationDelivery(
            manifest_active=manifest_active,
            deliver=self._deliver,
            read_ready=read_ready,
            read_fact=read_fact,
            read_phases=read_phases,
            transition=transition,
            current_instant=current_instant,
            schedule=schedule or schedule_on_loop,
        )

    @property
    def diagnostics(self) -> Mapping[str, int]:
        return self._delivery.diagnostics

    def attach_cycle(self, request_cycle: Callable[[], None]) -> None:
        self._delivery.attach_cycle(request_cycle)

    def on_runtime_health(self, occurrence: Any) -> None:
        self._delivery.on_runtime_health(occurrence)

    def admit_pending(self, cycle: Any, coordinator: Any, ingress: Any) -> None:
        self._delivery.admit_pending(cycle, coordinator, ingress)

    def on_batch_committed(self, cycle_id: int) -> None:
        self._delivery.on_batch_committed(cycle_id)

    def deliver_uncommitted(self) -> None:
        self._delivery.deliver_uncommitted()

    async def rebuild_ready(self) -> None:
        await self._delivery.rebuild_ready()

    async def after_batch_committed(self, cycle_id: int) -> None:
        await self._delivery.after_batch_committed(cycle_id)

    async def _deliver(self, fact: HouseFact, tag: str, address: str) -> str | None:
        recipients = tuple(
            recipient
            for recipient in self._active_recipients()
            if recipient.administrator and recipient.endpoints
        )
        if not recipients:
            accepted = await self._fallback(tag, address)
            if accepted:
                self._fire_event(fact, "persistent_notification")
                return "persistent_notification"
            return "failed_fallback"

        locale = getattr(self._hass.config, "language", "en")
        title, message = render_system_health(fact, locale, self._templates)
        all_reached = True
        for recipient in recipients:
            reached = False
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
                    reached = True
                except Exception:
                    _LOGGER.warning("Heima V3 notify endpoint failed: %s", endpoint.service)
            all_reached &= reached
        if not all_reached:
            return None
        self._fire_event(fact, "notify")
        return "notify"

    def _fire_event(self, fact: HouseFact, channel: str) -> None:
        value = fact.value
        assert isinstance(value, OperationalEventValue)
        bus = getattr(self._hass, "bus", None)
        if bus is not None:
            bus.async_fire(
                "heima_notification",
                {
                    "notification_kind": fact.fact_type,
                    "family": "attention",
                    "audiences": ["administrators"],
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
