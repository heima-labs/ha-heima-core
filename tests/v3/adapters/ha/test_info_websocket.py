"""CA4-206 build identity and administrator Info projection."""

import asyncio
import json
import sqlite3
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.build_info import load_build_identity
from custom_components.heima.v3.adapters.ha.info_websocket import register_info_websocket
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.storage.read_composed_generation import read_last_system_manifest
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    prepare_composed_generation_schema,
)


def _package(tmp_path: Path) -> Path:
    package = tmp_path / "heima"
    (package / "frontend").mkdir(parents=True)
    (package / "frontend" / "heima-panel-v3.js").write_text(
        'const bundle = "HEIMA_BUNDLE_ID:0123456789abcdef";'
    )
    (package / "frontend" / "build-record.json").write_text(
        json.dumps({"panel_bundle_id": "0123456789abcdef", "source_revision": "abc123"})
    )
    (package / "manifest.json").write_text(json.dumps({"version": "3.0.0-dev"}))
    (package / "module.py").write_text("loaded = True\n")
    return package


@pytest.mark.spec("CA4-206/S1")
@pytest.mark.spec("CA4-206/S2")
@pytest.mark.spec("CA4-206/S6")
def test_loaded_identity_is_stable_until_restart_and_ignores_interpreter_cache(tmp_path):
    package = _package(tmp_path)
    first = load_build_identity(package)
    assert first.panel_bundle_id == "0123456789abcdef"
    assert first.source_revision == "abc123"
    assert not first.restart_required()
    cache = package / "__pycache__"
    cache.mkdir()
    (cache / "module.cpython-313.pyc").write_bytes(b"cache")
    assert not first.restart_required()
    (package / "module.py").write_text("loaded = False\n")
    assert first.restart_required()
    second = load_build_identity(package)
    assert second.build_fingerprint != first.build_fingerprint
    assert not second.restart_required()


@pytest.mark.spec("CA4-206/S5")
def test_missing_build_record_preserves_bundle_identity(tmp_path):
    package = _package(tmp_path)
    (package / "frontend" / "build-record.json").unlink()
    identity = load_build_identity(package)
    assert identity.panel_bundle_id == "0123456789abcdef"
    assert identity.source_revision is None


@pytest.mark.spec("CA4-206/S1")
@pytest.mark.spec("CA4-206/S11")
def test_last_system_commit_precedes_a_newer_administrator_commit():
    connection = sqlite3.connect(":memory:")
    connection.execute("BEGIN")
    prepare_composed_generation_schema(connection)
    for sequence, actor in ((1, "system"), (2, "ha-user-1")):
        manifest = {
            "composed_generation_id": f"g{sequence}",
            "previous_composed_generation_id": None if sequence == 1 else "g1",
            "layers": [
                {"layer": layer, "generation_id": f"{layer}-1", "definition_fingerprint": "f1"}
                for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
            ],
            "impact_fingerprint": "impact",
            "invalidated_dependents": ["layer5:r1"] if sequence == 1 else [],
            "actor_ref": actor,
            "effective_at": f"2026-11-25T10:00:0{sequence}.000000+00:00",
        }
        connection.execute(
            "INSERT INTO composed_generations_v1 "
            "(sequence, composed_generation_id, previous_composed_generation_id, "
            "manifest_bytes, effective_at) VALUES (?, ?, ?, ?, ?)",
            (
                sequence,
                f"g{sequence}",
                manifest["previous_composed_generation_id"],
                canonical_json_bytes(manifest),
                manifest["effective_at"],
            ),
        )
    latest = read_last_system_manifest(connection)
    assert latest is not None
    assert latest.composed_generation_id == "g1"
    assert latest.invalidated_dependents == ("layer5:r1",)


class _Api:
    def __init__(self):
        self.handlers = {}
        self._type = None

    def websocket_command(self, schema):
        self._type = schema["type"]
        return lambda handler: handler

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, handler):
        self.handlers[self._type] = handler


class _Connection:
    def __init__(self, admin):
        self.user = SimpleNamespace(is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


@pytest.mark.spec("CA4-206/S7")
@pytest.mark.spec("CA4-206/S9")
@pytest.mark.spec("CA4-206/S11")
def test_info_survives_missing_generation_and_history_error_and_rejects_guest(
    monkeypatch, tmp_path
):
    package = _package(tmp_path)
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

    async def unavailable():
        raise RuntimeError("database not ready")

    runtime = SimpleNamespace(active_composition=None, read_info_records=unavailable)
    register_info_websocket(
        SimpleNamespace(async_add_executor_job=executor), runtime, load_build_identity(package)
    )
    guest = _Connection(False)
    asyncio.run(api.handlers["heima/v3/system/info"](None, guest, {"id": 1}))
    assert guest.errors[0][:2] == (1, "unauthorized")
    assert guest.results == []
    admin = _Connection(True)
    asyncio.run(api.handlers["heima/v3/system/info"](None, admin, {"id": 2}))
    versions = admin.results[0][1]["versions"]
    assert versions["active_generation"] is None
    assert versions["last_system_commit"] is None
    assert versions["errors"]["last_system_commit"] == "history_unreadable"
    assert versions["panel_bundle_id"] == "0123456789abcdef"
    assert versions["home_assistant_version"] == "2026.11.0"
    assert versions["code_upgrade_versions"]["resolver_kinds"]["room_occupancy"] == 1
    assert (
        versions["code_upgrade_versions"]["reaction_descriptors"]["routine.actuation_bundle"] == "1"
    )


@pytest.mark.spec("CA4-206/S1")
@pytest.mark.spec("CA4-206/S11")
def test_info_shows_system_commit_invalidations_and_active_generation(monkeypatch, tmp_path):
    package = _package(tmp_path)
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

    system = SimpleNamespace(
        composed_generation_id="g-system",
        effective_at="2026-11-25T10:00:00Z",
        invalidated_dependents=("layer5:r1", "layer4:k1"),
        actor_ref="system",
    )

    async def records():
        return system, {"composed_generations_v1": 1}

    runtime = SimpleNamespace(
        active_composition=SimpleNamespace(producers=SimpleNamespace(manifest=system)),
        read_info_records=records,
    )
    register_info_websocket(
        SimpleNamespace(async_add_executor_job=executor), runtime, load_build_identity(package)
    )
    admin = _Connection(True)
    asyncio.run(api.handlers["heima/v3/system/info"](None, admin, {"id": 3}))
    versions = admin.results[0][1]["versions"]
    assert versions["last_system_commit"] == {
        "manifest_id": "g-system",
        "instant": "2026-11-25T10:00:00Z",
        "invalidated_dependents": 2,
        "actor_role": "system",
    }
    assert versions["active_generation"]["manifest_id"] == "g-system"
    assert versions["persisted_schemas"] == {"composed_generations_v1": 1}
    assert versions["restart_required"] is False
