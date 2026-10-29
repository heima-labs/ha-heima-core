"""Authenticated websocket preview of a first-start composed change set."""

import json
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.canonical_json import canonical_json_bytes
from .binding_reader import HAStateRegistry
from .first_start_change_set import stage_first_start_change_set
from .first_start_preview import stage_first_start_preview
from .startup import HAStartupRuntime


class _Hass(Protocol):
    states: HAStateRegistry


class _Connection(Protocol):
    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    change_set: dict[str, object]


def register_preview_websocket(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Register admin preview; candidate staging makes no durable write."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def preview(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message["id"], "not_ready", "Committed configuration has not been restaged"
            )
            return
        if runtime.active_composition is not None:
            connection.send_error(message["id"], "conflict", "First-start base is no longer active")
            return
        try:
            area_registry = import_module("homeassistant.helpers.area_registry")
            areas = area_registry.async_get(hass).areas
            change_set = message["change_set"]
            registry = stage_first_start_change_set(
                change_set,
                area_names={area_id: area.name for area_id, area in areas.items()},
                states=hass.states,
            )
            candidate = stage_first_start_preview(registry)
            edits = cast(list[dict[str, object]], change_set["edits"])
            changes = [
                {
                    "object_kind": edit["object_kind"],
                    "object_id": edit["object_id"],
                    "operation": "add",
                    "fields": {
                        field: {"old": None, "new": value}
                        for field, value in cast(dict[str, object], edit["payload"]).items()
                    },
                }
                for edit in edits
            ]
        except (TypeError, ValueError) as error:
            connection.send_result(message["id"], {"errors": [{"message": str(error)}]})
            return
        connection.send_result(
            message["id"],
            {
                "base_composed_generation_id": None,
                "changes": changes,
                "impact": json.loads(canonical_json_bytes(candidate.impact)),
                "impact_fingerprint": candidate.impact.fingerprint,
                "errors": [],
            },
        )

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/change_set/preview", "change_set": dict}
        )(websocket_api.require_admin(preview)),
    )
