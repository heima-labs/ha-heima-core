"""Room edit validation reuses the real Layer-2 Room stager and HA area snapshot."""

from types import SimpleNamespace

from custom_components.heima.v3.adapters.ha import change_set_websocket


class _Connection:
    def __init__(self, *, admin=True):
        self.user = SimpleNamespace(is_admin=admin)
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
        assert schema["type"] == "heima/v3/change_set/validate_edit"
        return lambda handler: handler

    def require_admin(self, handler):
        def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.handler = handler


def _registered(monkeypatch, *, stored=None, areas=None):
    api = _WebsocketAPI()
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas=areas or {}))

    def imported(name):
        if name == "homeassistant.components.websocket_api":
            return api
        assert name == "homeassistant.helpers.area_registry"
        return area_registry

    monkeypatch.setattr(change_set_websocket, "import_module", imported)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None))
    change_set_websocket.register_validate_edit_websocket(
        hass, SimpleNamespace(stored_composition=stored)
    )
    return api.handler, hass


def _room_edit(**changes):
    payload = {
        "room_id": "living",
        "ha_area_id": None,
        "display_name": "Living",
        "floor": 0,
        "enclosure": "interior",
    }
    payload.update(changes)
    return {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def test_room_add_uses_real_stager_and_ha_area_snapshot(monkeypatch):
    handler, hass = _registered(monkeypatch, areas={"area-living": SimpleNamespace(name="Living")})
    connection = _Connection()
    handler(
        hass, connection, {"id": 1, "edit": _room_edit(ha_area_id="area-living", display_name=None)}
    )
    assert connection.results == [(1, {"errors": []})]
    handler(hass, connection, {"id": 2, "edit": _room_edit(ha_area_id="missing")})
    assert "absent" in connection.results[1][1]["errors"][0]["message"]


def test_invalid_room_shape_and_non_admin_reject_before_staging(monkeypatch):
    handler, hass = _registered(monkeypatch)
    admin = _Connection()
    handler(hass, admin, {"id": 3, "edit": _room_edit(floor=True)})
    assert "field type" in admin.results[0][1]["errors"][0]["message"]
    user = _Connection(admin=False)
    handler(hass, user, {"id": 4, "edit": _room_edit()})
    assert user.errors[0][:2] == (4, "unauthorized")
    assert user.results == []


def test_stored_manifest_cannot_be_validated_before_restage(monkeypatch):
    handler, hass = _registered(monkeypatch, stored=object())
    admin = _Connection()
    handler(hass, admin, {"id": 5, "edit": _room_edit()})
    assert admin.errors[0][:2] == (5, "not_ready")
