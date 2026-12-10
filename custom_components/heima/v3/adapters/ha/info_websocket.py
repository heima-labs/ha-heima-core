"""Administrator-only build and runtime Info slow-path query."""

import platform
from datetime import UTC, datetime
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.generations import ComposedGenerationManifest
from ...runtime.change_set_preview import CORE_OCCUPANCY_VERSIONS, ChangeSetPreview
from ...runtime.core_formula_bootstrap import build_core_formula_registry
from ...runtime.reaction_descriptors import REGISTERED_REACTION_DESCRIPTORS
from .build_info import BuildIdentity
from .health_section import HealthHost, build_health_section
from .startup import HAStartupRuntime


class _User(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _User | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int


def process_start() -> datetime | None:
    try:
        psutil = import_module("psutil")
        return datetime.fromtimestamp(psutil.Process().create_time(), UTC)
    except ImportError, OSError:
        return None


def _manifest_view(manifest: ComposedGenerationManifest | None) -> dict[str, object] | None:
    if manifest is None:
        return None
    return {
        "manifest_id": manifest.composed_generation_id,
        "instant": manifest.effective_at,
        "invalidated_dependents": len(manifest.invalidated_dependents),
        "actor_role": "system" if manifest.actor_ref == "system" else "administrator",
    }


def _versions() -> dict[str, object]:
    formulas = build_core_formula_registry().freeze()
    return {
        "formulas": {key: value.implementation_version for key, value in sorted(formulas.items())},
        "resolver_kinds": dict(sorted(CORE_OCCUPANCY_VERSIONS.items())),
        "reaction_descriptors": {
            item.reaction_descriptor_id: item.version for item in REGISTERED_REACTION_DESCRIPTORS
        },
        "reaction_profiles": {},
        "extensions": {},
    }


async def build_versions(
    hass: object,
    runtime: HAStartupRuntime,
    identity: BuildIdentity,
    started: datetime | None,
    active: ChangeSetPreview | None,
) -> dict[str, object]:
    """Build the shared Info and diagnostics versions section."""
    now = datetime.now(UTC)
    errors: dict[str, str] = {}
    try:
        changed = await hass.async_add_executor_job(identity.restart_required)  # type: ignore[attr-defined]
    except OSError:
        changed = None
        errors["restart_required"] = "package_unreadable"
    try:
        last_system, schemas = await runtime.read_info_records()
    except RuntimeError:
        last_system, schemas = None, {}
        errors["last_system_commit"] = "history_unreadable"
        errors["persisted_schemas"] = "schema_unreadable"
    manifest = None if active is None else active.producers.manifest
    core_version = identity.core_version
    if core_version is None:
        errors["core_version"] = "manifest_unreadable"
    ha_version = getattr(import_module("homeassistant.const"), "__version__", None)
    return {
        "core_version": core_version,
        "build_fingerprint": identity.build_fingerprint,
        "source_revision": identity.source_revision,
        "home_assistant_version": ha_version,
        "python_version": platform.python_version(),
        "panel_bundle_id": identity.panel_bundle_id,
        "process_start": None if started is None else started.isoformat(),
        "uptime_seconds": None if started is None else max(0, (now - started).total_seconds()),
        "restart_required": changed,
        "last_system_commit": _manifest_view(last_system),
        "active_generation": _manifest_view(manifest),
        "persisted_schemas": schemas,
        "code_upgrade_versions": _versions(),
        "errors": errors,
    }


def register_info_websocket(
    hass: object, runtime: HAStartupRuntime, identity: BuildIdentity
) -> None:
    """Register Info without depending on active health or a restaged manifest."""
    api = import_module("homeassistant.components.websocket_api")
    started = process_start()

    async def info(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        if user is None or not user.is_admin:
            connection.send_error(message["id"], "unauthorized", "Administrator role is required")
            return
        connection.send_result(
            message["id"],
            {
                "versions": await build_versions(
                    hass, runtime, identity, started, runtime.active_composition
                )
            },
        )

    api.async_register_command(
        hass,
        api.websocket_command({"type": "heima/v3/system/info"})(api.async_response(info)),
    )

    async def health(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        if user is None or not user.is_admin:
            connection.send_error(message["id"], "unauthorized", "Administrator role is required")
            return
        connection.send_result(message["id"], build_health_section(cast(HealthHost, hass)))

    api.async_register_command(
        hass,
        api.websocket_command({"type": "heima/v3/system/health"})(api.async_response(health)),
    )
