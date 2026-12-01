"""Home Assistant fallback channel for Layer-6 notifications."""

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any, Literal

from ...contracts.instants import EvidenceInstant
from ...runtime.notification_delivery import NotificationDelivery, ReadyNotification
from ...runtime.system_health_notification import SYSTEM_HEALTH_TAG
from ...storage.notification_outbox_port import NotificationOutboxPort
from ...storage.writer_host import SQLiteWriterHost
from .clock_source import SystemClockSource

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
    ) -> None:
        self._hass = hass
        self._texts = texts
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
            fallback=self._fallback,
            read_ready=read_ready,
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

    async def _fallback(self, kind: str, operation_id: str) -> bool:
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
            return False
        return True
