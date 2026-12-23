"""The overview and todo websocket handlers use HA identity and current heads."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import panel_governance_websocket
from custom_components.heima.v3.adapters.ha.house_avatar_feed import HouseAvatarFeed
from tests.v3.runtime.test_house_avatar import _fact
from tests.v3.runtime.test_panel_governance_projection import _snapshot

_HASS = SimpleNamespace(config=SimpleNamespace(latitude=-33.9))


class _Connection:
    def __init__(self, user):
        self.user = user
        self.results = []
        self.errors = []

    def send_result(self, message_id, result):
        self.results.append((message_id, result))

    def send_error(self, message_id, code, message):
        self.errors.append((message_id, code, message))


class _API:
    def __init__(self):
        self.handlers = {}

    def websocket_command(self, schema):
        return lambda handler: self.handlers.setdefault(schema["type"], handler)

    def async_response(self, handler):
        return handler

    def async_register_command(self, _hass, _handler):
        pass

    def now(self):
        return datetime(2026, 7, 14, 9, 0)

    def async_get(self, _hass):
        return SimpleNamespace(async_get_area=lambda _area_id: None)


@pytest.mark.asyncio
async def test_role_filtered_queries_take_identity_only_from_ha(monkeypatch):
    api = _API()
    monkeypatch.setattr(panel_governance_websocket, "import_module", lambda _: api)
    from custom_components.heima.v3.adapters.ha import room_effective_names

    monkeypatch.setattr(room_effective_names, "import_module", lambda _: api)
    snapshot = _snapshot()

    async def current():
        return snapshot

    runtime = SimpleNamespace(
        stored_composition=object(),
        active_composition=snapshot.active,
        panel_governance_snapshot=current,
    )
    avatar = HouseAvatarFeed()
    avatar.facts["presence"] = _fact("presence", "away")
    panel_governance_websocket.register_panel_governance_websocket(_HASS, runtime, avatar)
    guest = _Connection(SimpleNamespace(id="guest-1", is_admin=False, language="en"))
    await api.handlers["heima/v3/overview"](object(), guest, {"id": 1, "is_admin": True})
    assert guest.results == [(1, {"avatar": {"state": "home", "season": "winter"}})]
    await api.handlers["heima/v3/todo"](object(), guest, {"id": 2, "person_id": "person-1"})
    assert guest.errors[0][:2] == (2, "unauthorized")
    resident = _Connection(SimpleNamespace(id="resident-1", is_admin=False, language="it"))
    await api.handlers["heima/v3/todo"](object(), resident, {"id": 3})
    assert resident.results[0][1]["items"][0]["reaction_id"] == "living_lights"
    admin = _Connection(SimpleNamespace(id="admin", is_admin=True, language="en"))
    await api.handlers["heima/v3/overview"](object(), admin, {"id": 4})
    assert admin.results[0][1]["consent_authority"]["authority_generation_id"] == "authority-1"
    assert admin.results[0][1]["avatar"] == {"state": "home", "season": "winter"}
    await api.handlers["heima/v3/overview"](object(), resident, {"id": 5})
    assert resident.results[1][1]["avatar"] == {"state": "away", "season": "winter"}


@pytest.mark.asyncio
async def test_unrestaged_configuration_and_anonymous_user_get_no_data(monkeypatch):
    api = _API()
    monkeypatch.setattr(panel_governance_websocket, "import_module", lambda _: api)
    runtime = SimpleNamespace(stored_composition=object(), active_composition=None)
    panel_governance_websocket.register_panel_governance_websocket(
        _HASS, runtime, HouseAvatarFeed()
    )
    missing = _Connection(None)
    await api.handlers["heima/v3/overview"](object(), missing, {"id": 1})
    assert missing.errors[0][:2] == (1, "unauthorized")
    admin = _Connection(SimpleNamespace(id="admin", is_admin=True))
    await api.handlers["heima/v3/overview"](object(), admin, {"id": 2})
    assert admin.errors[0][:2] == (2, "not_ready")
