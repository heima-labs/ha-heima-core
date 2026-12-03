"""DIAG-1 shared export and administrator boundary."""

import asyncio
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from custom_components.heima.diagnostics import async_get_config_entry_diagnostics
from custom_components.heima.v3.adapters.ha.build_info import load_build_identity
from custom_components.heima.v3.adapters.ha.diagnostics import register_diagnostics_websocket
from custom_components.heima.v3.adapters.ha.info_websocket import (
    build_versions,
    register_info_websocket,
)
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.runtime.health_projection import HealthProjection


class _Api:
    def __init__(self):
        self.handlers = {}
        self.schemas = {}

    def websocket_command(self, schema):
        def bind(handler):
            self.schemas[schema["type"]] = schema
            self.handlers[schema["type"]] = handler
            return handler

        return bind

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, _handler):
        assert _hass is self.hass


class _Connection:
    def __init__(self, admin):
        self.user = SimpleNamespace(is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


@pytest.fixture
def setup(monkeypatch, tmp_path: Path):
    from custom_components.heima.v3.adapters.ha import diagnostics, info_websocket

    started = datetime(2026, 12, 3, 10, tzinfo=UTC)
    monkeypatch.setattr(diagnostics, "_process_start", lambda: started)
    monkeypatch.setattr(info_websocket, "_process_start", lambda: started)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 3, 11, tzinfo=tz)

    monkeypatch.setattr(info_websocket, "datetime", FrozenDateTime)
    voluptuous = ModuleType("voluptuous")

    class Optional:
        def __init__(self, key, default):
            self.key = key
            self.default = default

    class In:
        def __init__(self, values):
            self.values = values

    voluptuous.Optional = Optional
    voluptuous.In = In
    monkeypatch.setitem(sys.modules, "voluptuous", voluptuous)
    package = tmp_path / "heima"
    package.mkdir()
    (package / "manifest.json").write_text('{"version": "3.0.0-dev"}')
    identity = load_build_identity(package)
    api = _Api()
    websocket = ModuleType("homeassistant.components.websocket_api")
    websocket.websocket_command = api.websocket_command
    websocket.async_response = api.async_response
    websocket.async_register_command = api.async_register_command
    const = ModuleType("homeassistant.const")
    const.__version__ = "2026.11.0"
    monkeypatch.setitem(sys.modules, "homeassistant.components.websocket_api", websocket)
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)

    async def executor(target):
        return target()

    async def records():
        return None, {}

    health = HealthProjection()
    health.rebuild(manifest_active=False)
    runtime = SimpleNamespace(active_composition=None, read_info_records=records)
    hass = SimpleNamespace(
        data={"heima": runtime, "heima_build_identity": identity, "heima_health": health},
        async_add_executor_job=executor,
    )
    api.hass = hass
    register_info_websocket(hass, runtime, identity)
    register_diagnostics_websocket(hass, runtime, identity)
    return api, hass, runtime


def _query(api, hass, kind, admin=True, **fields):
    connection = _Connection(admin)
    message = {"type": kind, "id": 1, **fields}
    if kind == "heima/v3/diagnostics":
        optional = next(key for key in api.schemas[kind] if hasattr(key, "default"))
        allowed = api.schemas[kind][optional].values
        message["window"] = fields.get("window", optional.default)
        if message["window"] not in allowed:
            raise ValueError("Invalid window")
    asyncio.run(api.handlers[kind](hass, connection, message))
    return connection


def test_entry_points_share_sections_and_versions_with_no_active_manifest(setup):
    api, hass, _runtime = setup
    queried = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    downloaded = asyncio.run(async_get_config_entry_diagnostics(hass, object()))
    info = _query(api, hass, "heima/v3/system/info").results[0][1]
    assert (
        set(queried)
        == set(downloaded)
        == {"schema", "generated_at", "versions", "generation", "health"}
    )
    assert queried["schema"] == downloaded["schema"] == "heima_diagnostics_v1"
    assert datetime.fromisoformat(queried["generated_at"]).tzinfo == UTC
    assert (
        queried["generation"]
        == downloaded["generation"]
        == {
            "composed_generation_id": None,
            "manifest": None,
            "configuration": {},
        }
    )
    assert queried["health"] == downloaded["health"]
    assert queried["versions"] == downloaded["versions"]
    assert queried["health"]["state"] == "error"
    assert queried["health"]["runtime_error_causes"] == ["no_active_manifest"]
    assert queried["versions"] == info["versions"]
    assert queried["versions"] == {
        "core_version": "3.0.0-dev",
        "build_fingerprint": hass.data["heima_build_identity"].build_fingerprint,
        "source_revision": None,
        "home_assistant_version": "2026.11.0",
        "python_version": platform.python_version(),
        "panel_bundle_id": None,
        "process_start": "2026-12-03T10:00:00+00:00",
        "uptime_seconds": 3600.0,
        "restart_required": False,
        "last_system_commit": None,
        "active_generation": None,
        "persisted_schemas": {},
        "code_upgrade_versions": info["versions"]["code_upgrade_versions"],
        "errors": {},
    }


def test_resident_rejected_and_window_schema(setup):
    api, hass, _runtime = setup
    denied = _query(api, hass, "heima/v3/diagnostics", admin=False)
    assert denied.errors == [(1, "unauthorized", "Administrator role is required")]
    assert denied.results == []
    accepted = _query(api, hass, "heima/v3/diagnostics", window="7d")
    assert accepted.results[0][0] == 1
    assert accepted.results[0][1]["schema"] == "heima_diagnostics_v1"
    optional = next(key for key in api.schemas["heima/v3/diagnostics"] if hasattr(key, "default"))
    assert (optional.key, optional.default) == ("window", "24h")
    with pytest.raises(ValueError, match="Invalid window"):
        _query(api, hass, "heima/v3/diagnostics", window="30d")


def test_query_passes_selected_window_to_shared_builder(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    windows = []

    async def build(_hass, _runtime, _identity, window="24h"):
        windows.append(window)
        return {"schema": "heima_diagnostics_v1"}

    monkeypatch.setattr(diagnostics, "build_diagnostics", build)
    _query(api, hass, "heima/v3/diagnostics", window="7d")
    _query(api, hass, "heima/v3/diagnostics")
    assert windows == ["7d", "24h"]


def test_raising_section_does_not_block_others(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken(_runtime):
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "_generation", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["generation"] == {"section_error": "ValueError"}
    assert "private personal detail" not in str(result)
    assert result["versions"]["core_version"] == "3.0.0-dev"
    assert result["health"]["state"] == "error"


def test_missing_health_projection_is_section_error(setup):
    api, hass, _runtime = setup
    del hass.data["heima_health"]
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["health"] == {"section_error": "LookupError"}
    assert result["generation"]["manifest"] is None


def test_versions_section_failure_keeps_generation_and_health(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    async def broken(*_args):
        raise RuntimeError("private personal detail")

    monkeypatch.setattr(diagnostics, "build_versions", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["versions"] == {"section_error": "RuntimeError"}
    assert result["generation"]["manifest"] is None
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)


def test_process_start_failure_is_a_versions_section_error(setup, monkeypatch):
    api, hass, _runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken():
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "_process_start", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["versions"] == {"section_error": "ValueError"}
    assert result["generation"]["manifest"] is None
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)


def test_versions_partial_read_failures_are_kept(setup):
    _api, hass, _runtime = setup

    async def executor(_target):
        raise OSError("private file path")

    async def records():
        raise RuntimeError("private database path")

    identity = SimpleNamespace(
        core_version=None,
        build_fingerprint="fingerprint",
        source_revision=None,
        panel_bundle_id=None,
        restart_required=lambda: False,
    )
    hass.async_add_executor_job = executor
    runtime = SimpleNamespace(active_composition=None, read_info_records=records)
    versions = asyncio.run(
        build_versions(hass, runtime, identity, datetime(2026, 12, 3, 10, tzinfo=UTC))
    )
    assert versions["restart_required"] is None
    assert versions["persisted_schemas"] == {}
    assert versions["errors"] == {
        "restart_required": "package_unreadable",
        "last_system_commit": "history_unreadable",
        "persisted_schemas": "schema_unreadable",
        "core_version": "manifest_unreadable",
    }


def test_versions_missing_ha_version_and_zero_uptime(setup, monkeypatch):
    _api, hass, runtime = setup
    monkeypatch.delattr(sys.modules["homeassistant.const"], "__version__")
    started = datetime(2026, 12, 3, 11, tzinfo=UTC)
    versions = asyncio.run(
        build_versions(hass, runtime, hass.data["heima_build_identity"], started)
    )
    assert versions["home_assistant_version"] is None
    assert versions["uptime_seconds"] == 0


def test_active_manifest_and_configuration_use_object_projection(setup, monkeypatch):
    api, hass, runtime = setup
    from custom_components.heima.v3.adapters.ha import diagnostics

    manifest = ComposedGenerationManifest(
        "generation-1",
        None,
        tuple(
            LayerGenerationRef(layer, f"{layer}-1", "fingerprint")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        "2026-12-03T10:00:00.000000+00:00",
    )
    runtime.active_composition = SimpleNamespace(producers=SimpleNamespace(manifest=manifest))
    monkeypatch.setattr(diagnostics, "_OBJECT_KINDS", frozenset({"room", "sensor"}))

    def objects(active, kind):
        assert active is runtime.active_composition
        return [{"object_kind": kind, "object_id": f"{kind}-1"}]

    monkeypatch.setattr(diagnostics, "_objects", objects)
    health = hass.data["heima_health"]
    health.activate_manifest(restage_mismatch=False)
    health.set_degradation("zeta", True)
    health.set_degradation("alpha", True)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["generation"]["composed_generation_id"] == "generation-1"
    assert result["generation"]["manifest"]["layers"][0]["layer"] == "layer2"
    assert result["generation"]["configuration"] == {
        "room": [{"object_kind": "room", "object_id": "room-1"}],
        "sensor": [{"object_kind": "sensor", "object_id": "sensor-1"}],
    }
    assert result["health"]["state"] == "degraded"
    assert result["health"]["degradation_codes"] == ["alpha", "zeta"]
    assert result["health"]["persistence"] == {"write_failing": False}
