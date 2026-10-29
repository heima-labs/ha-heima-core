"""The V3 session command takes identity and admin authority from HA."""

import sys
from types import ModuleType, SimpleNamespace

import pytest

from custom_components import heima
from custom_components.heima.v3.adapters.ha import session_websocket


class _Connection:
    def __init__(self, user):
        self.user = user
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _WebsocketAPI:
    def __init__(self):
        self.commands = []

    def websocket_command(self, schema):
        assert schema == {"type": "heima/v3/session"}
        return lambda handler: handler

    def async_register_command(self, hass, handler):
        self.commands.append((hass, handler))


def _handler(monkeypatch, stored_composition=None):
    api = _WebsocketAPI()
    monkeypatch.setattr(session_websocket, "import_module", lambda _: api)
    hass = object()
    session_websocket.register_session_websocket(
        hass,
        SimpleNamespace(stored_composition=stored_composition, active_composition=None),
    )
    assert len(api.commands) == 1
    assert api.commands[0][0] is hass
    return api.commands[0][1], hass


def test_session_uses_authenticated_ha_admin_and_no_client_role(monkeypatch):
    handler, hass = _handler(monkeypatch)
    admin = _Connection(SimpleNamespace(id="ha-admin", is_admin=True))
    handler(hass, admin, {"id": 7, "role": "resident"})
    assert admin.results == [
        (
            7,
            {
                "ha_user_id": "ha-admin",
                "actor": {"household_role": "none", "ha_admin": True},
                "roles": ["administrator"],
                "person_id": None,
                "recipient_id": None,
                "consent_authority": False,
            },
        )
    ]
    non_admin = _Connection(SimpleNamespace(id="ha-guest", is_admin=False))
    handler(hass, non_admin, {"id": 8, "role": "administrator"})
    assert non_admin.results[0][1]["roles"] == []
    assert non_admin.results[0][1]["actor"] == {
        "household_role": "none",
        "ha_admin": False,
    }


def test_session_rejects_missing_authentication_or_unrestaged_manifest(monkeypatch):
    handler, hass = _handler(monkeypatch)
    anonymous = _Connection(None)
    handler(hass, anonymous, {"id": 3})
    assert anonymous.errors[0][:2] == (3, "unauthorized")
    assert anonymous.results == []

    handler, hass = _handler(monkeypatch, stored_composition=object())
    admin = _Connection(SimpleNamespace(id="ha-admin", is_admin=True))
    handler(hass, admin, {"id": 4})
    assert admin.errors[0][:2] == (4, "not_ready")
    assert admin.results == []


@pytest.mark.asyncio
async def test_ha_setup_registers_session_and_closes_failed_registration(
    monkeypatch, tmp_path
):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)

    class Runtime:
        def __init__(self):
            self.closed = False
            self.stored_composition = None
            self.active_listener = None

        def listen_active_composition(self, listener):
            self.active_listener = listener

        async def aclose(self):
            self.closed = True

    runtime = Runtime()

    async def start(_path):
        return runtime

    monkeypatch.setattr(heima, "start_ha_runtime", start)
    monkeypatch.setattr(
        heima, "restage_first_start_composition", lambda hass, owner: None
    )
    registered = []
    monkeypatch.setattr(
        heima,
        "register_session_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima, "register_object_websocket", lambda hass, owner: registered.append(owner)
    )
    monkeypatch.setattr(
        heima,
        "register_validate_edit_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima,
        "register_preview_websocket",
        lambda hass, owner: registered.append(owner),
    )
    monkeypatch.setattr(
        heima, "register_apply_websocket", lambda hass, owner: registered.append(owner)
    )
    scheduled = []
    started = []

    class FakeCycle:
        def __init__(self, _hass, _runtime, preview):
            self.preview = preview

        def start(self):
            started.append(self.preview)

        async def aclose(self):
            pass

    monkeypatch.setattr(heima, "HAActiveSensorCycle", FakeCycle)
    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda name: str(tmp_path / name)),
        bus=SimpleNamespace(async_listen_once=lambda event, callback: None),
        data={},
        states=SimpleNamespace(get=lambda _entity_id: None),
        loop=SimpleNamespace(call_soon_threadsafe=scheduled.append),
    )
    assert await heima.async_setup(hass, {})
    assert registered == [runtime, runtime, runtime, runtime, runtime]
    assert hass.data["heima"] is runtime
    preview = object()
    runtime.active_listener(preview)
    assert started == []
    scheduled.pop()()
    assert started == [preview]

    def fail(_hass, _runtime):
        raise RuntimeError("registration failed")

    monkeypatch.setattr(heima, "register_session_websocket", fail)
    hass.data.clear()
    assert not await heima.async_setup(hass, {})
    assert runtime.closed
    assert "heima" not in hass.data


@pytest.mark.asyncio
async def test_stored_composition_restages_after_ha_started(monkeypatch, tmp_path):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)
    runtime = SimpleNamespace(
        stored_composition=object(),
        aclose=lambda: None,
        listen_active_composition=lambda _listener: None,
    )

    async def start(_path):
        return runtime

    monkeypatch.setattr(heima, "start_ha_runtime", start)
    restaged = []
    monkeypatch.setattr(
        heima,
        "restage_first_start_composition",
        lambda hass, owner: restaged.append(owner),
    )
    for name in (
        "register_session_websocket",
        "register_object_websocket",
        "register_validate_edit_websocket",
        "register_preview_websocket",
        "register_apply_websocket",
    ):
        monkeypatch.setattr(heima, name, lambda hass, owner: None)
    listeners = {}
    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda name: str(tmp_path / name)),
        bus=SimpleNamespace(
            async_listen_once=lambda event, callback: listeners.setdefault(
                event, callback
            )
        ),
        data={},
        states=SimpleNamespace(get=lambda _entity_id: None),
        is_running=False,
    )
    assert await heima.async_setup(hass, {})
    assert restaged == []
    listeners["started"](None)
    assert restaged == [runtime]
