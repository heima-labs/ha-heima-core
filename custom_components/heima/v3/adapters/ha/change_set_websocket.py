"""Layer-8 change-set validation at the authenticated HA websocket boundary."""

from importlib import import_module
from typing import Literal, Protocol, TypedDict, cast

from ...runtime.room_staging import Room, stage_rooms
from .startup import HAStartupRuntime


class _HAUser(Protocol):
    is_admin: bool


class _Connection(Protocol):
    user: _HAUser | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    edit: object


_EDIT_FIELDS = frozenset(
    {"owner_layer", "object_kind", "object_id", "operation", "expected_fingerprint", "payload"}
)
_ROOM_FIELDS = frozenset({"room_id", "ha_area_id", "display_name", "floor", "enclosure"})


def _room_edit(raw: object) -> Room:
    if type(raw) is not dict or raw.keys() != _EDIT_FIELDS:
        raise ValueError("Edit needs the complete configuration-edit field set")
    edit = cast(dict[str, object], raw)
    if (edit["owner_layer"], edit["object_kind"], edit["operation"]) != (
        "layer2",
        "room",
        "add",
    ):
        raise ValueError("This validator currently accepts a Layer-2 Room add")
    if edit["expected_fingerprint"] is not None:
        raise ValueError("A Room add has no expected fingerprint")
    payload = edit["payload"]
    if type(payload) is not dict or payload.keys() != _ROOM_FIELDS:
        raise ValueError("Room add needs a complete Room definition")
    fields = cast(dict[str, object], payload)
    if fields["room_id"] != edit["object_id"]:
        raise ValueError("Room edit id differs from its definition")
    if (
        type(fields["room_id"]) is not str
        or (fields["ha_area_id"] is not None and type(fields["ha_area_id"]) is not str)
        or (fields["display_name"] is not None and type(fields["display_name"]) is not str)
        or type(fields["floor"]) is not int
        or type(fields["enclosure"]) is not str
        or fields["enclosure"] not in ("interior", "exterior")
    ):
        raise ValueError("Room definition has an invalid field type")
    return Room(
        fields["room_id"],
        fields["ha_area_id"],
        fields["display_name"],
        fields["floor"],
        cast(Literal["interior", "exterior"], fields["enclosure"]),
    )


def register_validate_edit_websocket(hass: object, runtime: HAStartupRuntime) -> None:
    """Register the Room edit admission path; preview composes accepted edits later."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def validate_edit(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None:
            connection.send_error(
                message["id"], "not_ready", "Committed configuration has not been restaged"
            )
            return
        try:
            room = _room_edit(message["edit"])
            area_registry = import_module("homeassistant.helpers.area_registry")
            areas = area_registry.async_get(hass).areas
            stage_rooms(
                (room,), ha_area_names={area_id: area.name for area_id, area in areas.items()}
            )
        except (TypeError, ValueError) as error:
            connection.send_result(message["id"], {"errors": [{"message": str(error)}]})
            return
        connection.send_result(message["id"], {"errors": []})

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/change_set/validate_edit", "edit": dict}
        )(websocket_api.require_admin(validate_edit)),
    )
