"""Authenticated websocket preview of a first-start composed change set."""

import json
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.canonical_json import canonical_json_bytes
from ...runtime.change_set_preview import stage_change_set_preview
from ...runtime.change_set_staging import decode_change_set, stage_change_set
from ...runtime.staging_error import (
    StagingFailure,
    StaleChangeSetBase,
    failing_edit,
    staging_error_for_failure,
)
from ...runtime.successor_change_set import decode_successor_change_set
from ...storage.read_composed_generation import StoredLayerDefinition
from .binding_reader import HAStateRegistry
from .change_set_snapshot import (
    snapshot_registry_ha,
    snapshot_registry_ha_with_persons,
)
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

    async def preview(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        try:
            change_set = message["change_set"]
            active = runtime.active_composition
            decoded = (
                decode_change_set(change_set)
                if active is None
                else decode_successor_change_set(change_set, active)
            )
            snapshot = (
                await snapshot_registry_ha_with_persons(
                    hass,
                    sensors=decoded.definitions.sensors,
                    actuators=decoded.definitions.actuators,
                    persons=decoded.definitions.persons,
                )
                if decoded.definitions.persons
                else snapshot_registry_ha(
                    hass,
                    sensors=decoded.definitions.sensors,
                    actuators=decoded.definitions.actuators,
                )
            )
            registry = stage_change_set(decoded, snapshot)
            candidate = (
                stage_change_set_preview(registry, layer5_edits=decoded.layer5_edits)
                if active is None
                else stage_change_set_preview(
                    registry,
                    stored_layer5=cast(StoredLayerDefinition, active.records[3]),
                    base_composed_generation_id=active.producers.manifest.composed_generation_id,
                )
            )
        except StaleChangeSetBase as stale:
            connection.send_error(message["id"], "conflict", str(stale))
            return
        except StagingFailure as failure:
            if failure.owner_layer is None:
                edits = message["change_set"].get("edits")
                if isinstance(edits, list) and len(edits) == 1:
                    failure.bind_edit(edits[0])
            if failure.owner_layer is None:
                connection.send_error(
                    message["id"], "invalid_format", "Candidate has no edit reference"
                )
                return
            connection.send_result(message["id"], {"errors": [failure.as_error().as_dict()]})
            return
        except (TypeError, ValueError) as error:
            connection.send_result(
                message["id"],
                {
                    "errors": [
                        staging_error_for_failure(
                            error, failing_edit(message["change_set"], error)
                        ).as_dict()
                    ]
                },
            )
            return
        connection.send_result(
            message["id"],
            {
                "base_composed_generation_id": candidate.impact.base_composed_generation_id,
                "changes": list(decoded.changes),
                "impact": json.loads(canonical_json_bytes(candidate.impact)),
                "impact_fingerprint": candidate.impact.fingerprint,
                "errors": [],
            },
        )

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/change_set/preview", "change_set": dict}
        )(websocket_api.require_admin(websocket_api.async_response(preview))),
    )
