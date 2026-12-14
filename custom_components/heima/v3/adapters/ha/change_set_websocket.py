"""Layer-8 change-set validation at the authenticated HA websocket boundary."""

from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...runtime.change_set_preview import stage_change_set_preview
from ...runtime.change_set_staging import decode_change_set, stage_change_set
from ...runtime.staging_error import StagingFailure, StaleChangeSetBase
from ...runtime.successor_change_set import decode_successor_change_set
from ...storage.read_composed_generation import StoredLayerDefinition
from .binding_reader import HAStateRegistry
from .change_set_snapshot import (
    _HassWithServices,
    snapshot_notify_services,
    snapshot_registry_ha,
    snapshot_registry_ha_with_persons,
)
from .failing_edit_recovery import stage_without_failing_edits
from .reaction_resources import reaction_descriptor_labels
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
    voluptuous = import_module("voluptuous")

    async def validate_edit(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        capability_results: dict[str, dict[str, object]] = {}
        target = message["edit"]
        target_reaction_id = None
        if isinstance(target, dict):
            if target.get("object_kind") == "reaction":
                target_reaction_id = target.get("object_id")

        async def stage(change_set: dict[str, object]) -> None:
            active = runtime.active_composition
            decoded = (
                decode_change_set(change_set, target_edit=message["edit"])
                if active is None
                else decode_successor_change_set(
                    change_set,
                    active,
                    target_edit=message["edit"],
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
            if active is None:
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
                    capability_results=capability_results,
                )
            else:
                stage_change_set_preview(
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
                    capability_results=capability_results,
                )

        try:
            await stage(cast(dict[str, object], message["change_set"]))
        except StaleChangeSetBase as stale:
            connection.send_error(message["id"], "conflict", str(stale))
            return
        except StagingFailure as failure:
            if failure.owner_layer is None:
                connection.send_error(
                    message["id"], "invalid_format", "Edit has no object reference"
                )
                return
            if target_reaction_id is not None:
                if not capability_results.get(cast(str, target_reaction_id)):
                    target_edit = cast(dict[str, object], target)
                    target_identity = (
                        target_edit.get("owner_layer"),
                        target_edit.get("object_kind"),
                        target_edit.get("object_id"),
                    )
                    try:
                        await stage_without_failing_edits(
                            cast(dict[str, object], message["change_set"]),
                            stage,
                            first_failure=failure,
                            protected_edit=cast(tuple[str, str, str], target_identity),
                        )
                    except StagingFailure, ValueError:
                        pass
            connection.send_result(
                message["id"],
                {
                    "errors": [failure.as_error().as_dict()],
                    **capability_results.get(cast(str, target_reaction_id), {}),
                },
            )
            return
        connection.send_result(
            message["id"],
            {
                "errors": [],
                **capability_results.get(cast(str, target_reaction_id), {}),
            },
        )

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/change_set/validate_edit",
                voluptuous.Required("edit"): dict,
                voluptuous.Required("change_set"): dict,
            }
        )(websocket_api.require_admin(websocket_api.async_response(validate_edit))),
    )
