"""Layer-8 object queries over the currently installed composition."""

from importlib import import_module
from typing import Protocol, TypedDict

from .startup import HAStartupRuntime

_OBJECT_KINDS = frozenset(
    {
        "room",
        "opening",
        "zone",
        "zone_role_binding",
        "person",
        "declared_context_source",
        "guest_stay_defaults",
        "sensor",
        "fusion_rule",
        "actuator",
        "extension_producer",
        "learning_definition",
        "extension_analyzer",
        "semantic_resolver_definition",
        "reaction",
        "guard_profile",
        "comfort_trajectory_prerequisite",
        "recipient",
        "house_endpoint",
        "family_options",
    }
)


class _HAUser(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _HAUser | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _ListMessage(TypedDict):
    id: int
    object_kind: str


class _GetMessage(_ListMessage):
    object_id: str


def register_object_websocket(hass: object, runtime: HAStartupRuntime) -> None:
    """Expose first-start queries without treating durable bytes as active state."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def list_objects(_hass: object, connection: _Connection, message: _ListMessage) -> None:
        if message["object_kind"] not in _OBJECT_KINDS:
            connection.send_error(message["id"], "invalid_format", "Unknown object kind")
            return
        if runtime.stored_composition is not None:
            connection.send_error(
                message["id"], "not_ready", "Committed configuration has not been restaged"
            )
            return
        connection.send_result(message["id"], {"composed_generation_id": None, "objects": []})

    def get_object(_hass: object, connection: _Connection, message: _GetMessage) -> None:
        if message["object_kind"] not in _OBJECT_KINDS:
            connection.send_error(message["id"], "invalid_format", "Unknown object kind")
            return
        if runtime.stored_composition is not None:
            connection.send_error(
                message["id"], "not_ready", "Committed configuration has not been restaged"
            )
            return
        connection.send_result(message["id"], {"composed_generation_id": None, "object": None})

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command({"type": "heima/v3/objects/list", "object_kind": str})(
            websocket_api.require_admin(list_objects)
        ),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/objects/get", "object_kind": str, "object_id": str}
        )(websocket_api.require_admin(get_object)),
    )
