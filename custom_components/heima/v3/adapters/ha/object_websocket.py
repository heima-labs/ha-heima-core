"""Layer-8 object queries over the currently installed composition."""

import json
from collections.abc import Mapping
from hashlib import sha256
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.canonical_json import canonical_json_bytes
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.reaction_descriptors import REGISTERED_REACTION_DESCRIPTORS
from ...runtime.registry_definition_fingerprint import project_registry_definition
from ...runtime.successor_change_set import _fingerprint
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


def _objects(active: ChangeSetPreview, kind: str) -> list[dict[str, object]]:
    if kind in ("reaction", "guard_profile"):
        archive = json.loads(active.records[3].definition_bytes)
        key = "definitions" if kind == "reaction" else "guard_profiles"
        id_key = "reaction_id" if kind == "reaction" else "guard_profile_id"
        return [
            {
                "object_kind": kind,
                "object_id": item[id_key],
                "definition": item,
                "fingerprint": sha256(canonical_json_bytes(item)).hexdigest(),
            }
            for item in archive.get(key, ())
        ]
    registry = active.registry
    definitions: Mapping[str, object]
    if kind == "room":
        definitions = registry.rooms.by_id
    elif kind == "opening":
        definitions = registry.topology.by_opening_id
    elif kind == "sensor":
        definitions = registry.sensors.by_id
    elif kind == "fusion_rule":
        definitions = registry.fusions.by_id
    elif kind == "person":
        definitions = registry.persons.by_person_id
    elif kind == "actuator":
        definitions = registry.actuators.by_id
    else:
        return []
    return [
        {
            "object_kind": kind,
            "object_id": object_id,
            "definition": project_registry_definition(definition),
            "fingerprint": _fingerprint(definition),
        }
        for object_id, definition in sorted(definitions.items())
    ]


def register_object_websocket(hass: object, runtime: HAStartupRuntime) -> None:
    """Expose only staged active objects, never raw stored bytes."""
    websocket_api = import_module("homeassistant.components.websocket_api")

    def list_objects(_hass: object, connection: _Connection, message: _ListMessage) -> None:
        if message["object_kind"] not in _OBJECT_KINDS:
            connection.send_error(message["id"], "invalid_format", "Unknown object kind")
            return
        active = runtime.active_composition
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        connection.send_result(
            message["id"],
            {
                "composed_generation_id": (
                    None if active is None else active.producers.manifest.composed_generation_id
                ),
                "objects": [] if active is None else _objects(active, message["object_kind"]),
            },
        )

    def get_object(_hass: object, connection: _Connection, message: _GetMessage) -> None:
        if message["object_kind"] not in _OBJECT_KINDS:
            connection.send_error(message["id"], "invalid_format", "Unknown object kind")
            return
        active = runtime.active_composition
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        connection.send_result(
            message["id"],
            {
                "composed_generation_id": (
                    None if active is None else active.producers.manifest.composed_generation_id
                ),
                "object": (
                    None
                    if active is None
                    else next(
                        (
                            item
                            for item in _objects(active, message["object_kind"])
                            if item["object_id"] == message["object_id"]
                        ),
                        None,
                    )
                ),
            },
        )

    def reaction_descriptors(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        connection.send_result(
            cast(int, message["id"]),
            {
                "descriptors": [
                    descriptor.admin_projection()
                    for descriptor in REGISTERED_REACTION_DESCRIPTORS
                    if "admin_direct" in descriptor.authoring_modes
                ]
            },
        )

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
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command({"type": "heima/v3/reactions/descriptors"})(
            websocket_api.require_admin(reaction_descriptors)
        ),
    )
