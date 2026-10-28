"""First-start object queries expose the null generation and enforce HA admin."""

from types import SimpleNamespace

from custom_components.heima.v3.adapters.ha import object_websocket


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
        self.commands = {}

    def websocket_command(self, schema):
        def decorate(handler):
            handler.command_schema = schema
            return handler

        return decorate

    def require_admin(self, handler):
        def guarded(hass, connection, message):
            if not connection.user.is_admin:
                connection.send_error(message["id"], "unauthorized", "Admin required")
                return
            handler(hass, connection, message)

        return guarded

    def async_register_command(self, hass, handler):
        self.commands[handler.command_schema["type"]] = (hass, handler)


def _commands(monkeypatch, stored_composition=None):
    api = _WebsocketAPI()
    monkeypatch.setattr(object_websocket, "import_module", lambda _: api)
    hass = object()
    object_websocket.register_object_websocket(
        hass, SimpleNamespace(stored_composition=stored_composition)
    )
    assert set(api.commands) == {"heima/v3/objects/list", "heima/v3/objects/get"}
    return {name: handler for name, (_, handler) in api.commands.items()}, hass


def test_first_start_object_queries_return_null_generation(monkeypatch):
    commands, hass = _commands(monkeypatch)
    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 1, "object_kind": "room"})
    commands["heima/v3/objects/get"](
        hass, admin, {"id": 2, "object_kind": "sensor", "object_id": "motion"}
    )
    assert admin.results == [
        (1, {"composed_generation_id": None, "objects": []}),
        (2, {"composed_generation_id": None, "object": None}),
    ]


def test_non_admin_rejects_before_runtime_and_unknown_kind_rejects(monkeypatch):
    commands, hass = _commands(monkeypatch, stored_composition=object())
    user = _Connection(admin=False)
    for name, message in (
        ("heima/v3/objects/list", {"id": 3, "object_kind": "room"}),
        ("heima/v3/objects/get", {"id": 4, "object_kind": "room", "object_id": "x"}),
    ):
        commands[name](hass, user, message)
    assert [error[:2] for error in user.errors] == [
        (3, "unauthorized"),
        (4, "unauthorized"),
    ]
    assert user.results == []

    admin = _Connection()
    commands["heima/v3/objects/list"](hass, admin, {"id": 5, "object_kind": "unknown"})
    commands["heima/v3/objects/list"](hass, admin, {"id": 6, "object_kind": "room"})
    assert [error[:2] for error in admin.errors] == [
        (5, "invalid_format"),
        (6, "not_ready"),
    ]
