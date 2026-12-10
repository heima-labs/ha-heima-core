"""Authenticated websocket preview of a first-start composed change set."""

import json
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...contracts.canonical_json import canonical_json_bytes
from ...runtime.change_set_preview import ChangeSetPreview, stage_change_set_preview
from ...runtime.change_set_staging import DecodedChangeSet, decode_change_set, stage_change_set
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
from .reaction_resources import reaction_descriptor_labels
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
    voluptuous = import_module("voluptuous")

    async def preview(_hass: object, connection: _Connection, message: _Message) -> None:
        if runtime.stored_composition is not None and runtime.active_composition is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        change_set = message["change_set"]
        remaining: dict[str, object] = change_set
        failures: list[StagingFailure] = []
        removed: set[tuple[str, str, str]] = set()
        try:
            active = runtime.active_composition
            while True:
                try:
                    decoded, candidate = await stage_preview(remaining, active)
                    break
                except StagingFailure as failure:
                    if failure.owner_layer is None:
                        raise
                    if failure.object_kind is None:
                        raise
                    if failure.object_id is None:
                        raise
                    edits = remaining.get("edits")
                    if not isinstance(edits, list):
                        raise
                    identity = (failure.owner_layer, failure.object_kind, failure.object_id)
                    matched = None
                    for edit in edits:
                        if not isinstance(edit, dict):
                            continue
                        if (
                            edit.get("owner_layer"),
                            edit.get("object_kind"),
                            edit.get("object_id"),
                        ) == identity:
                            matched = edit
                            break
                    if matched is None:
                        raise
                    reference = failure.params.get("reference_kind")
                    target: object = matched.get("payload")
                    path = failure.field_path if failure.field_path is not None else ""
                    for part in path.split("/")[1:]:
                        if isinstance(target, dict):
                            target = target.get(part)
                        elif isinstance(target, list):
                            if not part.isdigit():
                                target = None
                                break
                            if int(part) >= len(target):
                                target = None
                                break
                            target = target[int(part)]
                        else:
                            target = None
                            break
                    dependent = False
                    if failure.code == "unknown_reference":
                        if isinstance(reference, str):
                            if isinstance(target, str):
                                dependent = (reference, target) in {
                                    (kind, object_id) for _, kind, object_id in removed
                                }
                        if reference == "occupancy_claim":
                            if matched.get("object_kind") == "reaction":
                                for prior in cast(list[object], change_set.get("edits", [])):
                                    if not isinstance(prior, dict):
                                        continue
                                    if (
                                        prior.get("owner_layer"),
                                        prior.get("object_kind"),
                                        prior.get("object_id"),
                                    ) not in removed:
                                        continue
                                    if prior.get("object_kind") != "sensor":
                                        continue
                                    payload = prior.get("payload")
                                    if not isinstance(payload, dict):
                                        continue
                                    fact_type = payload.get("fact_type")
                                    if not isinstance(fact_type, str):
                                        continue
                                    if not fact_type.startswith("occupancy.evidence."):
                                        continue
                                    where = payload.get("where")
                                    subject = matched["payload"].get("subject")
                                    if not isinstance(where, dict):
                                        continue
                                    if not isinstance(subject, dict):
                                        continue
                                    if where.get("scope") != "room":
                                        continue
                                    if subject.get("scope") != "room":
                                        continue
                                    if where.get("room_id") == subject.get("room_id"):
                                        dependent = True
                                        break
                    if not dependent:
                        failures.append(failure)
                    removed.add(identity)
                    next_edits = [edit for edit in edits if edit is not matched]
                    if not next_edits:
                        break
                    remaining = {**remaining, "edits": next_edits}
            if failures:
                order = {
                    (edit.get("owner_layer"), edit.get("object_kind"), edit.get("object_id")): i
                    for i, edit in enumerate(cast(list[object], change_set.get("edits", [])))
                    if isinstance(edit, dict)
                }
                failures.sort(
                    key=lambda failure: order[
                        (failure.owner_layer, failure.object_kind, failure.object_id)
                    ]
                )
                connection.send_result(
                    message["id"],
                    {"errors": [failure.as_error().as_dict() for failure in failures]},
                )
                return
        except StaleChangeSetBase as stale:
            connection.send_error(message["id"], "conflict", str(stale))
            return
        except StagingFailure:
            connection.send_error(
                message["id"], "invalid_format", "Candidate has no edit reference"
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

    async def stage_preview(
        change_set: dict[str, object], active: ChangeSetPreview | None
    ) -> tuple[DecodedChangeSet, ChangeSetPreview]:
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
        candidate = (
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
        return decoded, candidate

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/change_set/preview", voluptuous.Required("change_set"): dict}
        )(websocket_api.require_admin(websocket_api.async_response(preview))),
    )
