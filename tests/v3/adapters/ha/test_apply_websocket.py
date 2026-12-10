"""HA admin authorization wraps the async apply before Layer-0 staging."""

import asyncio
from hashlib import sha256
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import apply_websocket
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.staging_error import StaleChangeSetBase


class _Connection:
    def __init__(self, *, admin):
        self.user = SimpleNamespace(id="user-1", is_admin=admin)
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _WebsocketAPI:
    Required = staticmethod(lambda key: key)

    def __init__(self):
        self.handler = None

    def websocket_command(self, schema):
        assert schema["type"] == "heima/v3/change_set/apply"
        return lambda handler: handler

    def async_response(self, handler):
        return lambda hass, connection, message: asyncio.create_task(
            handler(hass, connection, message)
        )

    def require_admin(self, handler):
        def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.handler = handler


@pytest.mark.asyncio
async def test_successor_apply_passes_current_consent_authority_to_decoder(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)

    def stale(_change_set, _active, *, consent_authority_person_ids):
        assert consent_authority_person_ids == ("p",)
        raise StaleChangeSetBase()

    async def authority_ids():
        return ("p",)

    monkeypatch.setattr(apply_websocket, "decode_successor_change_set", stale)
    runtime = SimpleNamespace(
        stored_composition=object(),
        active_composition=object(),
        replay_first_start=lambda *_args: None,
        replay_successor=lambda *_args: None,
        consent_authority_person_ids=authority_ids,
    )
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    apply_websocket.register_apply_websocket(hass, runtime)
    admin = _Connection(admin=True)
    api.handler(
        hass,
        admin,
        {
            "id": 5,
            "change_set": {"base_composed_generation_id": "base", "edits": []},
            "impact_fingerprint": None,
            "operation_id": "op-successor",
        },
    )
    await asyncio.sleep(0)
    assert [error[:2] for error in admin.errors] == [(5, "conflict")]
    assert admin.results == []


@pytest.mark.asyncio
async def test_non_admin_apply_is_rejected_before_layer0(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)
    monkeypatch.setattr(
        apply_websocket,
        "decode_change_set",
        lambda *_args, **_kwargs: pytest.fail("non-admin reached Layer 0"),
    )
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    runtime = SimpleNamespace(stored_composition=None)
    apply_websocket.register_apply_websocket(hass, runtime)
    message = {
        "id": 1,
        "change_set": {"base_composed_generation_id": None, "edits": []},
        "impact_fingerprint": None,
        "operation_id": "op-1",
    }
    user = _Connection(admin=False)
    api.handler(hass, user, message)
    await asyncio.sleep(0)
    assert user.errors[0][:2] == (1, "unauthorized")
    assert user.results == []


@pytest.mark.asyncio
async def test_admin_apply_reaches_commit_with_reviewed_fingerprint(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)
    registry = object()
    preview = object()
    decoded = SimpleNamespace(
        definitions=SimpleNamespace(sensors=(), actuators=(), persons=()),
        layer5_edits=(),
        layer6_edits=(),
    )
    monkeypatch.setattr(apply_websocket, "decode_change_set", lambda _change_set: decoded)
    monkeypatch.setattr(apply_websocket, "snapshot_registry_ha", lambda *_a, **_k: object())
    monkeypatch.setattr(apply_websocket, "stage_change_set", lambda *_a: registry)
    monkeypatch.setattr(
        apply_websocket,
        "stage_change_set_preview",
        lambda candidate, *, layer5_edits, layer6_edits, notify_services, labels: preview,
    )
    manifest = SimpleNamespace(
        composed_generation_id="generation-1",
        impact_fingerprint="reviewed-1",
        effective_at="2026-10-29T00:00:00Z",
    )
    calls = []
    replay_calls = []

    async def commit(candidate, **kwargs):
        calls.append((candidate, kwargs))
        return manifest

    runtime = SimpleNamespace(
        stored_composition=None,
        active_composition=None,
        replay_first_start=lambda *args: replay_calls.append(args),
        commit_first_start=commit,
    )
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    apply_websocket.register_apply_websocket(hass, runtime)
    admin = _Connection(admin=True)
    message = {
        "id": 2,
        "change_set": {"base_composed_generation_id": None, "edits": []},
        "impact_fingerprint": "reviewed-1",
        "operation_id": "op-admin",
    }
    api.handler(hass, admin, message)
    await asyncio.sleep(0)
    assert admin.errors == []
    assert admin.results == [
        (
            2,
            {
                "composed_generation_id": "generation-1",
                "impact_fingerprint": "reviewed-1",
                "effective_at": "2026-10-29T00:00:00Z",
            },
        )
    ]
    assert len(calls) == 1
    assert calls[0][0] is preview
    assert calls[0][1]["actor_ref"] == "user-1"
    assert calls[0][1]["reviewed_fingerprint"] == "reviewed-1"
    assert calls[0][1]["operation_id"] == "op-admin"
    fingerprint = sha256(canonical_json_bytes(message["change_set"])).hexdigest()
    assert calls[0][1]["change_set_fingerprint"] == fingerprint
    assert replay_calls == [("op-admin", fingerprint, "user-1", "reviewed-1")]


@pytest.mark.asyncio
async def test_admin_apply_rejects_nontext_impact_fingerprint_before_staging(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)
    monkeypatch.setattr(
        apply_websocket,
        "decode_change_set",
        lambda *_args, **_kwargs: pytest.fail("invalid review reached staging"),
    )
    runtime = SimpleNamespace(
        replay_first_start=lambda *_args: pytest.fail("invalid review replayed")
    )
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    apply_websocket.register_apply_websocket(hass, runtime)
    admin = _Connection(admin=True)
    api.handler(
        hass,
        admin,
        {
            "id": 3,
            "change_set": {"base_composed_generation_id": None, "edits": []},
            "impact_fingerprint": 42,
            "operation_id": "op-invalid-review",
        },
    )
    await asyncio.sleep(0)
    assert admin.errors[0][:2] == (3, "invalid_format")
    assert admin.results == []


@pytest.mark.asyncio
async def test_exact_retry_returns_first_result_before_restaging(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)
    monkeypatch.setattr(
        apply_websocket,
        "decode_change_set",
        lambda *_args, **_kwargs: pytest.fail("exact retry restaged"),
    )
    manifest = SimpleNamespace(
        composed_generation_id="generation-1",
        impact_fingerprint="reviewed-1",
        effective_at="2026-10-29T00:00:00Z",
    )
    runtime = SimpleNamespace(replay_first_start=lambda *_args: manifest)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    apply_websocket.register_apply_websocket(hass, runtime)
    admin = _Connection(admin=True)
    api.handler(
        hass,
        admin,
        {
            "id": 4,
            "change_set": {"base_composed_generation_id": None, "edits": []},
            "impact_fingerprint": "reviewed-1",
            "operation_id": "op-admin",
        },
    )
    await asyncio.sleep(0)
    assert admin.results == [
        (
            4,
            {
                "composed_generation_id": "generation-1",
                "impact_fingerprint": "reviewed-1",
                "effective_at": "2026-10-29T00:00:00Z",
            },
        )
    ]
    assert admin.errors == []
