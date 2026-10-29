"""Home Assistant bootstrap for the Heima V3 process continuity owner."""

import logging
from importlib import import_module
from pathlib import Path
from typing import Protocol

from .v3.adapters.ha.apply_websocket import register_apply_websocket
from .v3.adapters.ha.binding_reader import HAStateRegistry
from .v3.adapters.ha.change_set_websocket import register_validate_edit_websocket
from .v3.adapters.ha.object_websocket import register_object_websocket
from .v3.adapters.ha.preview_websocket import register_preview_websocket
from .v3.adapters.ha.session_websocket import register_session_websocket
from .v3.adapters.ha.startup import start_ha_runtime

_LOGGER = logging.getLogger(__name__)
DOMAIN = "heima"


class _HAConfig(Protocol):
    def path(self, filename: str) -> str: ...


class _HABus(Protocol):
    def async_listen_once(self, event_type: str, callback: object) -> object: ...


class _Hass(Protocol):
    config: _HAConfig
    bus: _HABus
    data: dict[str, object]
    states: HAStateRegistry


async def async_setup(hass: _Hass, config: object) -> bool:
    """Open the historical process gap before exposing V3 runtime state."""
    stop_event = import_module("homeassistant.const").EVENT_HOMEASSISTANT_STOP
    path = Path(hass.config.path("heima_v3.sqlite3"))
    try:
        runtime = await start_ha_runtime(path)
    except Exception:
        _LOGGER.exception("Heima V3 startup continuity opening failed")
        return False
    try:
        register_session_websocket(hass, runtime)
        register_object_websocket(hass, runtime)
        register_validate_edit_websocket(hass, runtime)
        register_preview_websocket(hass, runtime)
        register_apply_websocket(hass, runtime)
    except Exception:
        await runtime.aclose()
        _LOGGER.exception("Heima V3 websocket registration failed")
        return False
    hass.data[DOMAIN] = runtime

    async def stop(_event: object) -> None:
        await runtime.aclose()

    hass.bus.async_listen_once(stop_event, stop)
    return True
