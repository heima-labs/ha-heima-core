"""Home Assistant bootstrap for the Heima V3 process continuity owner."""

import asyncio
import logging
from asyncio import AbstractEventLoop
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from .v3.adapters.ha.active_cycle import HAActiveCycle
from .v3.adapters.ha.apply_websocket import register_apply_websocket
from .v3.adapters.ha.binding_reader import HAStateRegistry
from .v3.adapters.ha.build_info import BuildIdentity, load_build_identity
from .v3.adapters.ha.change_set_websocket import register_validate_edit_websocket
from .v3.adapters.ha.control_context_ingress import HAControlContextIngress
from .v3.adapters.ha.diagnostics import register_diagnostics_websocket
from .v3.adapters.ha.house_avatar_feed import HouseAvatarFeed
from .v3.adapters.ha.info_websocket import register_info_websocket
from .v3.adapters.ha.inventory_reconciliation import HAInventoryReconciler, _Bus
from .v3.adapters.ha.object_websocket import register_object_websocket
from .v3.adapters.ha.occupancy_entities import OccupancyEntityFeed
from .v3.adapters.ha.panel import register_panel
from .v3.adapters.ha.panel_governance_websocket import (
    register_panel_governance_websocket,
)
from .v3.adapters.ha.preview_websocket import register_preview_websocket
from .v3.adapters.ha.reaction_entities import ReactionAutomationFeed
from .v3.adapters.ha.reaction_governance_websocket import (
    register_reaction_governance_websocket,
)
from .v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from .v3.adapters.ha.resource_probe import HAResourceHealthRefresh
from .v3.adapters.ha.restart_composition import restage_first_start_composition
from .v3.adapters.ha.session_websocket import register_session_websocket
from .v3.adapters.ha.startup import start_ha_runtime
from .v3.adapters.ha.system_health_notifications import (
    HASystemHealthNotifications,
    load_notification_fallback_texts,
    load_notification_templates,
)
from .v3.runtime.health_projection import HealthProjection
from .v3.runtime.resource_health import RuntimeResourceHealthOwner
from .v3.runtime.resource_health_publication import RuntimeResourceHealthPublisher
from .v3.runtime.retry_queue_policy import RetryQueueBudget, retry_queue_budget
from .v3.storage.storage_format import StorageFormatRefused

_LOGGER = logging.getLogger(__name__)
DOMAIN = "heima"
PLATFORMS = ("binary_sensor", "sensor")


class _LiveResourceBudget:
    def __init__(self, hass: "_Hass") -> None:
        self._hass = hass
        self.latest = retry_queue_budget(None)

    def publish_budget(self, budget: RetryQueueBudget) -> None:
        self.latest = budget
        active = cast("HAActiveCycle | None", self._hass.data.get("heima_active_cycle"))
        if active is not None:
            active.publish_resource_budget(budget)


class _HAConfig(Protocol):
    def path(self, filename: str) -> str: ...


class _HAConfigEntries(Protocol):
    async def async_forward_entry_setups(
        self, entry: object, platforms: tuple[str, ...]
    ) -> None: ...


class _Hass(Protocol):
    config: _HAConfig
    config_entries: _HAConfigEntries
    bus: _Bus
    data: dict[str, object]
    states: HAStateRegistry
    loop: AbstractEventLoop

    async def async_add_executor_job(self, target: Callable[[], object]) -> object: ...


async def async_setup_entry(hass: _Hass, entry: object) -> bool:
    """Open the historical process gap before exposing V3 runtime state."""
    ha_const = import_module("homeassistant.const")
    stop_event = ha_const.EVENT_HOMEASSISTANT_STOP
    started_event = ha_const.EVENT_HOMEASSISTANT_STARTED
    path = Path(hass.config.path("heima_v3.sqlite3"))
    try:
        identity = cast(
            BuildIdentity,
            await hass.async_add_executor_job(lambda: load_build_identity(Path(__file__).parent)),
        )
        runtime = await start_ha_runtime(path)
    except StorageFormatRefused as error:
        _LOGGER.error(
            "Heima V3 heima_v3.sqlite3 storage format %s; expected %s. Remove the file to start empty",
            error.found,
            error.expected,
        )
        return False
    except Exception:
        _LOGGER.exception("Heima V3 startup continuity opening failed")
        return False
    avatar = HouseAvatarFeed()
    try:
        fallback_texts = cast(
            "dict[str, str]",
            await hass.async_add_executor_job(load_notification_fallback_texts),
        )
        notification_templates = cast(
            "dict[str, dict[str, str]]",
            await hass.async_add_executor_job(load_notification_templates),
        )
        await hass.async_add_executor_job(reaction_descriptor_labels)
        register_session_websocket(hass, runtime, identity)
        register_info_websocket(hass, runtime, identity)
        register_diagnostics_websocket(hass, runtime, identity)
        register_object_websocket(hass, runtime)
        register_validate_edit_websocket(hass, runtime)
        register_preview_websocket(hass, runtime)
        register_apply_websocket(hass, runtime)
        register_reaction_governance_websocket(hass, runtime)
        register_panel_governance_websocket(hass, runtime, avatar)
    except Exception:
        await runtime.aclose()
        _LOGGER.exception("Heima V3 websocket registration failed")
        return False
    try:
        await register_panel(hass)
    except Exception:
        _LOGGER.exception("Heima V3 panel registration failed")
    hass.data[DOMAIN] = runtime
    hass.data["heima_build_identity"] = identity
    occupancy = OccupancyEntityFeed()
    hass.data["heima_occupancy"] = occupancy
    automation = ReactionAutomationFeed()
    hass.data["heima_automation"] = automation
    notifications = HASystemHealthNotifications(
        hass,
        runtime.writer_host,
        runtime.cycle_clock,
        fallback_texts,
        manifest_active=lambda: runtime.active_composition is not None,
        active_recipients=lambda: (
            runtime.active_composition.layer6.recipients
            if runtime.active_composition is not None
            else ()
        ),
        templates=notification_templates,
        active_rooms=lambda: (
            runtime.active_composition.registry.rooms.by_id
            if runtime.active_composition is not None
            else {}
        ),
    )
    runtime.listen_configuration_reconciliation(notifications.on_configuration_reconciliation)
    health = HealthProjection(notifications)
    inventory = HAInventoryReconciler(hass, runtime, health)
    hass.data["heima_health"] = health
    resource_health = RuntimeResourceHealthOwner()
    resource_budget = _LiveResourceBudget(hass)
    resource_publisher = RuntimeResourceHealthPublisher(
        resource_health,
        resource_budget,
        lambda snapshot: health.set_degradation("probe_stale", snapshot.probe_stale),
    )
    resource_refresh = HAResourceHealthRefresh(resource_health, resource_publisher)
    hass.data["heima_resource_health"] = resource_health
    hass.data["heima_resource_budget"] = resource_budget
    await resource_refresh.bootstrap()
    hass.data["heima_system_health_notifications"] = notifications
    unsubscribe_outcome = runtime.writer_host.listen_outcome(health.record_write_outcome)
    if runtime.stored_composition is None:
        await notifications.rebuild_ready()
        health.rebuild(manifest_active=False)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    active_cycle: HAActiveCycle | None = None
    stopping = False
    # Process-scoped: a failed CA4-171 self-check must survive owner replacement.
    control = HAControlContextIngress.for_hass(hass)
    control.start(hass)

    async def refresh_automation() -> None:
        preview = runtime.active_composition
        if preview is None or stopping:
            return
        try:
            view = await runtime.frozen_reaction_authority()
            if runtime.active_composition is preview and not stopping:
                automation.apply_authority(view)
        except Exception:
            _LOGGER.exception("Heima V3 automation-state projection failed")

    def on_reaction_authority() -> None:
        hass.loop.call_soon_threadsafe(lambda: asyncio.create_task(refresh_automation()))

    unsubscribe_authority = runtime.listen_reaction_authority(on_reaction_authority)

    def on_active_composition(preview) -> None:
        def install_on_loop() -> None:
            nonlocal active_cycle
            if stopping:
                return
            try:
                health.activate_manifest(restage_mismatch=runtime.restage_mismatch)
                if active_cycle is None:
                    owner = HAActiveCycle(
                        hass,
                        runtime,
                        preview,
                        control=control,
                        notifications=notifications,
                        resource_health=resource_health,
                        resource_refresh=resource_refresh,
                        initial_resource_budget=resource_budget.latest,
                    )
                    active_cycle = owner
                    hass.data["heima_active_cycle"] = owner
                    notifications.attach_cycle(owner.request_cycle)
                    occupancy.activate(preview, owner.committed_states, avatar.declarations())
                    owner.start()
                else:
                    active_cycle.set_pending_composition(
                        preview,
                        lambda: occupancy.activate(
                            preview,
                            active_cycle.committed_states,
                            avatar.declarations(),
                        ),
                    )
            except Exception:
                _LOGGER.exception("Heima V3 active HA cycle installation failed")
            # A read-only entity projection must never prevent cycle installation.
            try:
                automation.activate(preview)
                asyncio.create_task(refresh_automation())
            except Exception:
                _LOGGER.exception("Heima V3 automation-state catalog activation failed")

        hass.loop.call_soon_threadsafe(install_on_loop)

    runtime.listen_active_composition(on_active_composition)

    if runtime.stored_composition is not None:
        if getattr(hass, "is_running", False):
            try:
                await restage_first_start_composition(hass, runtime)
            except Exception:
                _LOGGER.exception("Heima V3 stored composition restage failed")
            finally:
                inventory.start()
                health.rebuild(
                    manifest_active=runtime.active_composition is not None,
                    restage_mismatch=runtime.restage_mismatch,
                )
                await notifications.rebuild_ready()
        else:

            async def restage_when_started(_event: object) -> None:
                try:
                    await restage_first_start_composition(hass, runtime)
                except Exception:
                    _LOGGER.exception("Heima V3 stored composition restage failed")
                finally:
                    inventory.start()
                    health.rebuild(
                        manifest_active=runtime.active_composition is not None,
                        restage_mismatch=runtime.restage_mismatch,
                    )
                    await notifications.rebuild_ready()

            hass.bus.async_listen_once(started_event, restage_when_started)
    elif getattr(hass, "is_running", False):
        inventory.start()
    else:

        async def start_inventory_when_started(_event: object) -> None:
            inventory.start()

        hass.bus.async_listen_once(started_event, start_inventory_when_started)

    async def stop(_event: object) -> None:
        nonlocal stopping
        stopping = True
        hass.data.pop("heima_active_cycle", None)
        hass.data.pop("heima_system_health_notifications", None)
        notifications.close()
        await inventory.aclose()
        await resource_refresh.aclose()
        if active_cycle is not None:
            await active_cycle.aclose()
        occupancy.clear()
        avatar.clear()
        automation.clear()
        unsubscribers = cast(
            "list[Callable[[], None]]", hass.data.pop("heima_occupancy_unsubscribe", [])
        )
        for unsubscribe in unsubscribers:
            unsubscribe()
        automation_unsubscribers = cast(
            "list[Callable[[], None]]",
            hass.data.pop("heima_automation_unsubscribe", []),
        )
        for unsubscribe in automation_unsubscribers:
            unsubscribe()
        unsubscribe_authority()
        unsubscribe_outcome()
        control.close()
        await runtime.aclose()

    hass.bus.async_listen_once(stop_event, stop)
    return True
