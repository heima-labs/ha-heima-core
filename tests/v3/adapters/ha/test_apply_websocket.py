"""HA admin authorization wraps the async apply before Layer-0 staging."""

import asyncio
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import apply_websocket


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
async def test_non_admin_apply_is_rejected_before_layer0(monkeypatch):
    api = _WebsocketAPI()
    monkeypatch.setattr(apply_websocket, "import_module", lambda _name: api)
    monkeypatch.setattr(
        apply_websocket,
        "stage_first_start_change_set",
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
