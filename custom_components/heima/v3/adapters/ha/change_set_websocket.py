"""Layer-8 change-set validation at the authenticated HA websocket boundary."""

from importlib import import_module
from typing import Protocol, TypedDict

from .binding_reader import HAStateRegistry
from .first_start_change_set import stage_first_start_change_set
from .startup import HAStartupRuntime


class _HAUser(Protocol):
    is_admin: bool


class _Hass(Protocol):
    states: HAStateRegistry


class _Connection(Protocol):
    user: _HAUser | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    edit: object
    change_set: object


def register_validate_edit_websocket(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Validate an edit in its session change set against one candidate."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def validate_edit(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message["id"], "not_ready", "Committed configuration has not been restaged"
            )
            return
        if runtime.active_composition is not None:
            connection.send_error(message["id"], "conflict", "First-start base is no longer active")
            return
        try:
            change_set = message["change_set"]
            if type(change_set) is not dict or type(change_set.get("edits")) is not list:
                raise ValueError("Edit validation needs the session change set")
            if message["edit"] not in change_set["edits"]:
                raise ValueError("Edited object is absent from the session change set")
            area_registry = import_module("homeassistant.helpers.area_registry")
            areas = area_registry.async_get(hass).areas
            stage_first_start_change_set(
                change_set,
                area_names={area_id: area.name for area_id, area in areas.items()},
                states=hass.states,
            )
        except (TypeError, ValueError) as error:
            edit = message["edit"]
            reference = (
                {"object_kind": edit.get("object_kind"), "object_id": edit.get("object_id")}
                if type(edit) is dict
                else {}
            )
            connection.send_result(
                message["id"], {"errors": [{**reference, "message": str(error)}]}
            )
            return
        connection.send_result(message["id"], {"errors": []})

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/change_set/validate_edit", "edit": dict, "change_set": dict}
        )(websocket_api.require_admin(validate_edit)),
    )
