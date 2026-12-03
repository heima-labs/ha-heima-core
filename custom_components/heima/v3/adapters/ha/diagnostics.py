"""Administrator diagnostics export shared by the HA platform and websocket."""

from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...runtime.form_schema import plain
from ...runtime.health_projection import HealthProjection
from .build_info import BuildIdentity
from .info_websocket import _process_start, build_versions
from .object_websocket import _OBJECT_KINDS, _objects
from .startup import HAStartupRuntime


class _Hass(Protocol):
    data: dict[str, object]

    async def async_add_executor_job(self, target: Callable[[], object]) -> object: ...


class _User(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    window: str


def _generation(runtime: HAStartupRuntime) -> dict[str, object]:
    active = runtime.active_composition
    if active is None:
        return {"composed_generation_id": None, "manifest": None, "configuration": {}}
    manifest = active.producers.manifest
    return {
        "composed_generation_id": manifest.composed_generation_id,
        "manifest": plain(asdict(manifest)),
        "configuration": {kind: _objects(active, kind) for kind in sorted(_OBJECT_KINDS)},
    }


def _health(hass: _Hass) -> dict[str, object]:
    projection = hass.data.get("heima_health")
    if projection is None:
        raise LookupError("Health projection is unavailable")
    health = cast(HealthProjection, projection)
    return {
        "state": health.state,
        "runtime_error_causes": list(health.runtime.causes),
        "persistence": {"write_failing": health.persistence.write_failing},
        "degradation_codes": list(health.degradation_codes),
    }


async def build_diagnostics(
    hass: _Hass, runtime: HAStartupRuntime, identity: BuildIdentity, window: str = "24h"
) -> dict[str, object]:
    """Build independent sections; window is validated by the websocket schema."""
    result: dict[str, object] = {
        "schema": "heima_diagnostics_v1",
        "generated_at": datetime.now(UTC).isoformat(),
    }
    try:
        started = _process_start()
        result["versions"] = await build_versions(hass, runtime, identity, started)
    except Exception as error:
        result["versions"] = {"section_error": type(error).__name__}
    for name, sync_builder in (
        ("generation", lambda: _generation(runtime)),
        ("health", lambda: _health(hass)),
    ):
        try:
            result[name] = sync_builder()
        except Exception as error:
            result[name] = {"section_error": type(error).__name__}
    return result


def register_diagnostics_websocket(
    hass: _Hass, runtime: HAStartupRuntime, identity: BuildIdentity
) -> None:
    api = import_module("homeassistant.components.websocket_api")
    voluptuous = import_module("voluptuous")

    async def diagnostics(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        if user is None or not user.is_admin:
            connection.send_error(message["id"], "unauthorized", "Administrator role is required")
            return
        connection.send_result(
            message["id"],
            await build_diagnostics(hass, runtime, identity, message["window"]),
        )

    api.async_register_command(
        hass,
        api.websocket_command(
            {
                "type": "heima/v3/diagnostics",
                voluptuous.Optional("window", default="24h"): voluptuous.In(["24h", "7d"]),
            }
        )(api.async_response(diagnostics)),
    )
