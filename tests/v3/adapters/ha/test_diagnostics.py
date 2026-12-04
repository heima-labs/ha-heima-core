"""DIAG-1 shared export and administrator boundary."""

import asyncio
import platform
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from custom_components.heima.diagnostics import async_get_config_entry_diagnostics
from custom_components.heima.v3.adapters.ha.build_info import load_build_identity
from custom_components.heima.v3.adapters.ha.diagnostics import (
    _pseudonyms,
    _redact,
    register_diagnostics_websocket,
)
from custom_components.heima.v3.adapters.ha.info_websocket import (
    build_versions,
    register_info_websocket,
)
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.layer6_recipient_staging import NotificationRecipient
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from tests.v3.support.recipient_builders import recipient_candidate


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
    monkeypatch.setattr(diagnostics, "process_start", lambda: started)
    monkeypatch.setattr(info_websocket, "process_start", lambda: started)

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

    monkeypatch.setattr(diagnostics, "process_start", broken)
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
        build_versions(hass, runtime, identity, datetime(2026, 12, 3, 10, tzinfo=UTC), None)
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
        build_versions(hass, runtime, hass.data["heima_build_identity"], started, None)
    )
    assert versions["home_assistant_version"] is None
    assert versions["uptime_seconds"] == 0


def _preview(*, person=False, entity_id="person.p", linked=True):
    edits = []
    if person:
        edits.append(
            {
                "owner_layer": "layer2",
                "object_kind": "person",
                "object_id": "p",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": {"ha_person_id": "p", "household_role": "resident", "ha_user_id": "u"},
            }
        )
    edits.append(
        {
            "owner_layer": "layer6",
            "object_kind": "recipient",
            "object_id": "p" if linked else "recipient-original",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {
                "recipient_id": "p" if linked else "recipient-original",
                "ha_person_id": "p" if linked else None,
                "endpoints": [{"service": "notify.mobile_app_phone", "supports_actions": False}],
                "administrator": True,
            },
        }
    )
    return recipient_candidate(
        {"base_composed_generation_id": None, "edits": edits},
        person_source=HAPersonSource("p", entity_id, 0) if person else None,
    )


def _strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)
    elif isinstance(value, str):
        yield value


@pytest.mark.spec("CA4-232/S1")
@pytest.mark.spec("CA4-232/S4")
def test_active_configuration_and_person_redaction(setup):
    api, hass, runtime = setup
    preview = _preview(person=True)
    runtime.active_composition = SimpleNamespace(
        registry=preview.registry,
        records=preview.records,
        layer6=preview.layer6,
        producers=SimpleNamespace(
            manifest=replace(
                preview.producers.manifest,
                actor_ref="u",
                invalidated_dependents=("occupancy.evidence.person.p",),
            )
        ),
    )
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    downloaded = asyncio.run(async_get_config_entry_diagnostics(hass, object()))
    assert {key: value for key, value in result.items() if key != "generated_at"} == {
        key: value for key, value in downloaded.items() if key != "generated_at"
    }
    strings = set(_strings(result))
    assert not {"p", "u", "person.p", "notify.mobile_app_phone"} & strings
    assert not any(value.endswith(".p") for value in strings)
    assert "occupancy.evidence.person.person_1" in strings
    assert "person.person_1" in strings
    assert "person_1" in strings
    assert "ha_user_1" in strings
    assert "notify_target_1" in strings
    assert result["generation"]["composed_generation_id"] == (
        runtime.active_composition.producers.manifest.composed_generation_id
    )
    assert result["versions"]["active_generation"]["manifest_id"] == (
        runtime.active_composition.producers.manifest.composed_generation_id
    )
    assert _redact({"entity_id": "person.p"}, {}, frozenset()) == {"entity_id": "person.p"}
    configuration = result["generation"]["configuration"]
    assert set(configuration) == {record.ref.layer for record in runtime.active_composition.records}
    assert "guest_stay_defaults" in str(configuration["layer2"])
    fields = configuration["layer2"]["definitions"]["$fields"]
    assert fields["persons"][0]["$fields"]["ha_person_id"] == "person_1"
    assert fields["persons"][0]["$fields"]["ha_user_id"] == "ha_user_1"
    assert fields["person_sources"][0]["$fields"]["entity_id"] == "person.person_1"
    recipient = configuration["layer6"]["recipients"][0]
    assert recipient["recipient_id"] == recipient["ha_person_id"] == "person_1"
    assert recipient["endpoints"][0]["service"] == "notify_target_1"
    assert result["generation"]["manifest"]["actor_ref"] == "ha_user_1"


@pytest.mark.spec("CA4-232/S2")
def test_renamed_person_entity_follows_source(setup):
    api, _hass, runtime = setup
    runtime.active_composition = _preview(person=True, entity_id="person.renamed")
    strings = set(_strings(_query(api, _hass, "heima/v3/diagnostics").results[0][1]))
    assert "person.renamed" not in strings
    assert "person.person_1" in strings


@pytest.mark.spec("CA4-232/S5")
def test_no_person_preserves_other_entity_ids(setup):
    api, hass, runtime = setup
    runtime.active_composition = _preview(linked=False)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    strings = set(_strings(result))
    assert "recipient_1" in strings
    assert "notify_target_1" in strings
    assert result["generation"]["manifest"]["actor_ref"] == "ha_user_1"
    assert _redact({"entity_id": "device_tracker.p"}, {}, frozenset()) == {
        "entity_id": "device_tracker.p"
    }


@pytest.mark.spec("CA4-232/S3")
def test_tracker_entity_with_person_suffix_stays(setup):
    api, hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    mapping, person_ids = _pseudonyms(runtime.active_composition)
    assert _redact({"entity_id": "device_tracker.p"}, mapping, person_ids) == {
        "entity_id": "device_tracker.p"
    }
    assert _redact({"source_entity_id": "device_tracker.p"}, mapping, person_ids) == {
        "source_entity_id": "device_tracker.p"
    }
    assert _redact({"entity_id": "light.lamp"}, mapping, person_ids) == {"entity_id": "light.lamp"}
    assert _redact({"p": "occupancy.evidence.person.p"}, mapping, person_ids) == {
        "person_1": "occupancy.evidence.person.person_1"
    }
    assert (
        _query(api, hass, "heima/v3/diagnostics").results[0][1]["generation"]["manifest"]
        is not None
    )


@pytest.mark.spec("CA4-232/S4")
def test_entity_id_list_only_replaces_exact_person_entity(setup):
    _api, _hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    mapping, person_ids = _pseudonyms(runtime.active_composition)
    assert _redact(
        {
            "calendar_entity_ids": ["calendar.p", "person.p"],
            "fact_type": "occupancy.evidence.person.p",
        },
        mapping,
        person_ids,
    ) == {
        "calendar_entity_ids": ["calendar.p", "person.person_1"],
        "fact_type": "occupancy.evidence.person.person_1",
    }


def test_pseudonym_numbers_sort_original_values_and_cover_orphan_link():
    active = SimpleNamespace(
        registry=SimpleNamespace(
            persons=SimpleNamespace(
                persons=(Person("z", "resident", "u2"), Person("a", "guest", "u1"))
            ),
            person_producers=SimpleNamespace(sensors=()),
        ),
        layer6=SimpleNamespace(
            recipients=(
                NotificationRecipient("z-recipient", "z", (), True),
                NotificationRecipient("orphan", "gone", (), False),
                NotificationRecipient("unlinked", None, (), True),
            )
        ),
        producers=SimpleNamespace(manifest=SimpleNamespace(actor_ref="u0")),
    )
    mapping, person_ids = _pseudonyms(active)
    assert person_ids == frozenset({"a", "gone", "z"})
    assert {key: mapping[key] for key in ("a", "gone", "z")} == {
        "a": "person_1",
        "gone": "person_2",
        "z": "person_3",
    }
    assert mapping["z-recipient"] == "person_3"
    assert mapping["orphan"] == "person_2"
    assert mapping["unlinked"] == "recipient_1"
    assert [mapping[user] for user in ("u0", "u1", "u2")] == [
        "ha_user_1",
        "ha_user_2",
        "ha_user_3",
    ]


def test_system_actor_stays_when_same_text_is_a_user_id():
    active = SimpleNamespace(
        registry=SimpleNamespace(
            persons=SimpleNamespace(persons=()),
            person_producers=SimpleNamespace(sensors=()),
        ),
        layer6=SimpleNamespace(recipients=()),
        producers=SimpleNamespace(manifest=SimpleNamespace(actor_ref="system")),
    )
    mapping, _person_ids = _pseudonyms(active)
    assert "system" not in mapping


def test_pseudonym_map_failure_suppresses_generation_only(setup, monkeypatch):
    api, hass, runtime = setup
    runtime.active_composition = _preview(person=True)
    from custom_components.heima.v3.adapters.ha import diagnostics

    def broken(_active):
        raise ValueError("private personal detail")

    monkeypatch.setattr(diagnostics, "_pseudonyms", broken)
    result = _query(api, hass, "heima/v3/diagnostics").results[0][1]
    assert result["generation"] == {"section_error": "ValueError"}
    assert result["versions"]["core_version"] == "3.0.0-dev"
    assert result["health"]["state"] == "error"
    assert "private personal detail" not in str(result)
