"""Authenticated first-install composed apply through the HA websocket API."""

from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.generations import ComposedGenerationManifest
from ...runtime.change_set_preview import stage_change_set_preview
from ...runtime.change_set_staging import (
    decode_change_set,
    fingerprint_change_set,
    stage_change_set,
)
from ...runtime.successor_change_set import decode_successor_change_set
from ...storage.read_composed_generation import StoredLayerDefinition
from .binding_reader import HAStateRegistry
from .change_set_snapshot import (
    _HassWithServices,
    snapshot_notify_services,
    snapshot_registry_ha,
    snapshot_registry_ha_with_persons,
)
from .reaction_resources import reaction_descriptor_labels
from .startup import HAStartupRuntime


class _HAUser(Protocol):
    id: str
    is_admin: bool


class _Hass(Protocol):
    states: HAStateRegistry


class _Connection(Protocol):
    user: _HAUser | None

    def send_result(self, message_id: int, result: object) -> None: ...
    def send_error(self, message_id: int, code: str, message: str) -> None: ...


class _Message(TypedDict):
    id: int
    change_set: dict[str, object]
    impact_fingerprint: object
    operation_id: str


def register_apply_websocket(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Register admin apply; HA's role gate runs before scheduling the coroutine."""
    websocket_api = import_module("homeassistant.components.websocket_api")
    voluptuous = import_module("voluptuous")

    async def apply(_hass: object, connection: _Connection, message: _Message) -> None:
        user = connection.user
        if user is None:
            connection.send_error(message["id"], "unauthorized", "HA authentication is required")
            return
        reviewed = message["impact_fingerprint"]
        if reviewed is not None and type(reviewed) is not str:
            connection.send_error(message["id"], "invalid_format", "Invalid impact fingerprint")
            return
        change_set = message["change_set"]
        operation_id = message["operation_id"]
        try:
            fingerprint = fingerprint_change_set(change_set)
            replay = runtime.replay_first_start(operation_id, fingerprint, user.id, reviewed)
            if replay is not None:
                connection.send_result(message["id"], _result(replay))
                return
            if runtime.stored_composition is not None and runtime.active_composition is None:
                connection.send_error(
                    message["id"], "not_ready", "Committed configuration has not been restaged"
                )
                return
            active = runtime.active_composition
            if active is not None:
                replay = runtime.replay_successor(operation_id, fingerprint, user.id, reviewed)
                if replay is not None:
                    connection.send_result(message["id"], _result(replay))
                    return
            decoded = (
                decode_change_set(change_set)
                if active is None
                else decode_successor_change_set(
                    change_set,
                    active,
                    consent_authority_person_ids=await runtime.consent_authority_person_ids(),
                )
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
            preview = (
                stage_change_set_preview(
                    registry,
                    layer5_edits=decoded.layer5_edits,
                    layer6_edits=decoded.layer6_edits,
                    notify_services=(
                        snapshot_notify_services(cast(_HassWithServices, hass))
                        if decoded.layer6_edits
                        else frozenset()
                    ),
                    labels=reaction_descriptor_labels(),
                )
                if active is None
                else stage_change_set_preview(
                    registry,
                    stored_layer5=cast(StoredLayerDefinition, active.records[3]),
                    active=active,
                    layer5_edits=decoded.layer5_edits,
                    layer6_edits=decoded.layer6_edits,
                    notify_services=(
                        snapshot_notify_services(cast(_HassWithServices, hass))
                        if decoded.layer6_edits
                        else frozenset()
                    ),
                    retained_roots=await runtime.retained_reaction_roots(),
                    base_composed_generation_id=active.producers.manifest.composed_generation_id,
                    labels=reaction_descriptor_labels(),
                )
            )
            manifest = (
                await runtime.commit_first_start(
                    preview,
                    actor_ref=user.id,
                    operation_id=operation_id,
                    change_set_fingerprint=fingerprint,
                    reviewed_fingerprint=reviewed,
                )
                if active is None
                else await runtime.commit_successor(
                    preview,
                    base_composed_generation_id=active.producers.manifest.composed_generation_id,
                    actor_ref=user.id,
                    operation_id=operation_id,
                    change_set_fingerprint=fingerprint,
                    reviewed_fingerprint=reviewed,
                )
            )
        except ValueError as error:
            connection.send_error(message["id"], "conflict", str(error))
            return
        except RuntimeError:
            connection.send_error(message["id"], "commit_failed", "Configuration commit failed")
            return
        connection.send_result(message["id"], _result(manifest))

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/change_set/apply",
                voluptuous.Required("change_set"): dict,
                voluptuous.Required("impact_fingerprint"): object,
                voluptuous.Required("operation_id"): str,
            }
        )(websocket_api.require_admin(websocket_api.async_response(apply))),
    )


def _result(manifest: ComposedGenerationManifest) -> dict[str, str]:
    return {
        "composed_generation_id": manifest.composed_generation_id,
        "impact_fingerprint": manifest.impact_fingerprint,
        "effective_at": manifest.effective_at,
    }
