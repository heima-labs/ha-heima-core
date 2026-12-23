"""Small supported post-install Layer-2 edits against an exact active base."""

import json
from collections.abc import Mapping
from dataclasses import asdict
from typing import cast

from ..storage.decode_layer2_actuator import decode_layer2_actuator_definitions
from ..storage.decode_layer2_context import decode_layer2_context_definitions
from ..storage.decode_layer2_fusion import (
    decode_layer2_fusions,
    decode_layer2_generated_stability,
)
from ..storage.decode_layer2_inventory import decode_layer2_inventory
from ..storage.decode_layer2_sensor_inventory import decode_layer2_sensor_inventory
from ..storage.decode_layer2_spatial import decode_layer2_spatial_definitions
from ..storage.layer2_definition_archive import read_layer2_definition_archive
from ..storage.read_composed_generation import StoredLayerDefinition
from .actuator_staging import ActuatorDefaults
from .change_set_preview import ChangeSetPreview
from .change_set_staging import (
    DecodedChangeSet,
    _actuator,
    _opening,
    _person,
    _physical_fusion,
    _sensor,
    _zone,
    fingerprint_change_set,
)
from .core_formula_bootstrap import build_initial_core_unit_registry
from .fusion_staging import (
    Stability,
    generated_stability_default,
    is_core_generated_fusion_id,
)
from .ha_inventory_snapshot import (
    DERIVATION_SOURCES,
    DerivationAnswer,
    DerivationExclusion,
    DerivationKey,
    ReconciliationHold,
)
from .layer2_definition_json import decode_layer2_definition, encode_layer2_definition
from .layer5_definition_json import encode_layer5_definition
from .layer6_recipient_staging import decode_recipient, recipient_definitions
from .object_definition_fingerprint import object_definition_fingerprint
from .object_diff import object_diff
from .person_staging import Person
from .read_binding_inventory import StateReadBinding
from .registry_candidate import RegistryDefinitions
from .room_staging import Room, derived_room_ids, room_derivation_key, stage_rooms
from .staging_error import StagingFailure, StaleChangeSetBase

_SUPPORTED_SUCCESSOR_KINDS = frozenset(
    {
        ("layer2", "room"),
        ("layer2", "zone"),
        ("layer2", "opening"),
        ("layer2", "sensor"),
        ("layer2", "fusion_rule"),
        ("layer2", "actuator"),
        ("layer2", "actuator_defaults"),
        ("layer2", "person"),
        ("layer2", "reconciliation_hold"),
        ("layer2", "derivation_exclusion"),
        ("layer5", "reaction"),
        ("layer5", "guard_profile"),
        ("layer6", "recipient"),
    }
)


def _merge_room_diffs(
    changes: list[dict[str, object]],
    active_rooms: Mapping[str, Room],
    candidate_rooms: Mapping[str, Room],
) -> list[dict[str, object]]:
    """Keep one active-to-candidate preview diff for each changed Room."""
    merged = [change for change in changes if change["object_kind"] != "room"]
    for room_id in sorted(set(active_rooms) | set(candidate_rooms)):
        before = active_rooms.get(room_id)
        after = candidate_rooms.get(room_id)
        if before == after:
            continue
        operation = "add" if before is None else "remove" if after is None else "replace"
        merged.append(
            object_diff(
                "layer2",
                "room",
                room_id,
                operation,
                {} if before is None else encode_layer2_definition("room", before),
                {} if after is None else encode_layer2_definition("room", after),
            )
        )
    return merged


def consent_authority_person_failure(
    previous: Person, replacement: Person | None
) -> StagingFailure | None:
    """Reject authority-holder removal, reclassification, or loss of its HA user."""
    if replacement is None:
        path = None
    elif replacement.household_role != previous.household_role:
        path = "/household_role"
    elif previous.ha_user_id is not None and replacement.ha_user_id is None:
        path = "/ha_user_id"
    else:
        return None
    return StagingFailure(
        "conflict",
        path,
        "Remove the Person from household consent authority first",
        {"reference_kind": "household_consent_authority"},
    )


def _record_room_changes(
    key: DerivationKey,
    previous_answer: DerivationAnswer | None,
    previous_room: Room,
    replacement_room: Room,
) -> DerivationAnswer | None:
    values = dict(previous_answer.values) if previous_answer is not None else {}
    for field in ("display_name", "floor", "enclosure"):
        previous_value = getattr(previous_room, field)
        replacement_value = getattr(replacement_room, field)
        if replacement_value != previous_value:
            values["/" + field] = cast(str | int | None, replacement_value)
    return DerivationAnswer(key, values) if values else None


def _remove_reconciliation_hold(
    raw: dict[str, object], holds: tuple[ReconciliationHold, ...]
) -> ReconciliationHold:
    if raw["operation"] != "remove":
        raise StagingFailure(
            "unsupported", "/operation", "A reconciliation hold supports remove only"
        ).bind_edit(raw)
    object_id = raw["object_id"]
    previous = next(
        (hold for hold in holds if f"{hold.object_kind}:{hold.object_id}" == object_id),
        None,
    )
    if previous is None:
        raise StagingFailure(
            "unknown_reference", "/object_id", "Reconciliation hold is absent"
        ).bind_edit(raw)
    if raw["expected_fingerprint"] != object_definition_fingerprint(
        "reconciliation_hold", previous
    ):
        raise StagingFailure(
            "conflict",
            "/expected_fingerprint",
            "Reconciliation hold fingerprint is stale",
        ).bind_edit(raw)
    if raw["payload"] is not None:
        raise StagingFailure(
            "invalid_value", "/payload", "Remove edit must have a null payload"
        ).bind_edit(raw)
    return previous


def _reject_held_room_replace(
    holds: tuple[ReconciliationHold, ...], object_id: str, raw: dict[str, object]
) -> None:
    if any((hold.object_kind, hold.object_id) == ("room", object_id) for hold in holds):
        raise StagingFailure("conflict", "/object_id", "Remove the Room hold first").bind_edit(raw)


def decode_successor_change_set(
    change_set: object,
    active: ChangeSetPreview,
    *,
    target_edit: object | None = None,
    consent_authority_person_ids: tuple[str, ...] = (),
) -> DecodedChangeSet:
    """Decode supported Layer-2 adds, replacements, and removals.

    The complete candidate still passes every Layer-2 and composed-generation
    validator. A Person holding consent authority cannot be removed, reclassified,
    or lose its HA user until the immediate authority command removes that holder.
    """
    if type(change_set) is not dict or change_set.keys() != {
        "base_composed_generation_id",
        "edits",
    }:
        raise StagingFailure("required", None, "Successor change set needs its complete field set")
    base = active.producers.manifest.composed_generation_id
    if change_set["base_composed_generation_id"] != base:
        raise StaleChangeSetBase()
    edits = change_set["edits"]
    if type(edits) is not list or not edits:
        raise StagingFailure("required", None, "Successor change set needs edits")
    if target_edit is not None and target_edit not in edits:
        raise StagingFailure(
            "unknown_reference",
            None,
            "Edited object is absent from the session change set",
        )
    archive = read_layer2_definition_archive(cast(StoredLayerDefinition, active.records[0]))
    spatial = decode_layer2_spatial_definitions(archive)
    inventory_snapshot = decode_layer2_inventory(archive)
    context = decode_layer2_context_definitions(archive)
    sensors = decode_layer2_sensor_inventory(
        archive,
        unit_registry=build_initial_core_unit_registry(),
        # Staged HA-state unit contracts guarantee a StateReadBinding (sensor_input_staging).
        staged_source_units={
            cast(StateReadBinding, sensor.sensor_input.read.binding).entity_id: unit.source_unit
            for sensor in active.registry.sensors.sensors
            if (unit := sensor.sensor_input.unit_contract) is not None
            and unit.source_unit_authority == "ha_state_metadata"
        },
    )
    fusions = decode_layer2_fusions(archive)
    generated_stability = decode_layer2_generated_stability(archive)
    actuators = decode_layer2_actuator_definitions(archive)
    actuator_defaults = context.actuator_defaults
    rooms_by_id = {room.room_id: room for room in spatial.rooms}
    area_by_room_id = {
        room_id: DerivationKey("ha_area", area_id)
        for area_id, room_id in derived_room_ids(
            spatial.rooms, inventory_snapshot.snapshot, inventory_snapshot.exclusions
        ).items()
    }
    answers_by_key = {answer.key: answer for answer in inventory_snapshot.answers}
    removed_holds: set[str] = set()
    exclusions_by_key = {item.key: item for item in inventory_snapshot.exclusions}
    zones_by_id = {zone.zone_id: zone for zone in spatial.zones}
    openings_by_id = {opening.opening_id: opening for opening in spatial.openings}
    sensors_by_id = {sensor.sensor_id: sensor for sensor in sensors.sensors}
    fusions_by_id = {rule.fusion_id: rule for rule in fusions.rules}
    actuators_by_id = {actuator.actuator_id: actuator for actuator in actuators.actuators}
    persons_by_id = {person.ha_person_id: person for person in context.persons}
    stored_layer5 = cast(StoredLayerDefinition, active.records[3])
    layer5_archive = json.loads(stored_layer5.definition_bytes)
    layer5_objects = {
        "reaction": {item["reaction_id"]: item for item in layer5_archive["definitions"]},
        "guard_profile": {
            item["guard_profile_id"]: item for item in layer5_archive.get("guard_profiles", ())
        },
    }
    keys: list[tuple[str, str, str]] = []
    changes: list[dict[str, object]] = []
    layer5_edits: list[dict[str, object]] = []
    layer6_edits: list[dict[str, object]] = []
    recipients_by_id = {
        item.recipient_id: item
        for item in recipient_definitions(cast(StoredLayerDefinition, active.records[4]))
    }
    for raw in edits:
        if type(raw) is not dict or raw.keys() != {
            "owner_layer",
            "object_kind",
            "object_id",
            "operation",
            "expected_fingerprint",
            "payload",
        }:
            raise StagingFailure(
                "required", None, "Successor edit needs its complete field set"
            ).bind_edit(raw)
        layer, kind, object_id = (
            raw["owner_layer"],
            raw["object_kind"],
            raw["object_id"],
        )
        operation = raw["operation"]
        if not isinstance(layer, str):
            raise StagingFailure(
                "unsupported", "/object_kind", "Unsupported successor edit kind"
            ).bind_edit(raw)
        if not isinstance(kind, str):
            raise StagingFailure(
                "unsupported", "/object_kind", "Unsupported successor edit kind"
            ).bind_edit(raw)
        if type(object_id) is not str:
            raise StagingFailure(
                "unsupported", "/object_kind", "Unsupported successor edit kind"
            ).bind_edit(raw)
        layer5_add = (layer, kind) in (
            ("layer5", "reaction"),
            ("layer5", "guard_profile"),
        )
        if (layer, kind) not in _SUPPORTED_SUCCESSOR_KINDS:
            raise StagingFailure(
                "unsupported", "/object_kind", "Unsupported successor edit kind"
            ).bind_edit(raw)
        if operation not in ("add", "remove", "replace", "rename"):
            raise StagingFailure(
                "unsupported", "/operation", "Unsupported successor edit operation"
            ).bind_edit(raw)
        if operation == "rename" and not (layer == "layer5" and kind == "reaction"):
            raise StagingFailure(
                "unsupported", "/operation", "Only a Reaction supports rename"
            ).bind_edit(raw)
        keys.append((layer, kind, object_id))
        if (layer, kind) == ("layer2", "derivation_exclusion"):
            if operation not in ("add", "remove"):
                raise StagingFailure(
                    "unsupported",
                    "/operation",
                    "Exclusion supports add and remove only",
                ).bind_edit(raw)
            if operation == "add":
                payload = raw["payload"]
                if (
                    not isinstance(payload, dict)
                    or set(payload) != {"key"}
                    or not isinstance(payload["key"], dict)
                    or set(payload["key"]) != {"source", "source_id"}
                ):
                    raise StagingFailure(
                        "invalid_value", "/payload", "Exclusion needs a derivation key"
                    ).bind_edit(raw)
                source, source_id = (
                    payload["key"]["source"],
                    payload["key"]["source_id"],
                )
                if (
                    not isinstance(source, str)
                    or source not in DERIVATION_SOURCES
                    or not isinstance(source_id, str)
                    or not source_id
                ):
                    raise StagingFailure(
                        "invalid_value", "/payload/key", "Invalid derivation key"
                    ).bind_edit(raw)
                key = DerivationKey(source, source_id)
                if object_id != f"{source}:{source_id}":
                    raise StagingFailure(
                        "invalid_value", "/object_id", "Exclusion id differs from key"
                    ).bind_edit(raw)
                if raw["expected_fingerprint"] is not None:
                    raise StagingFailure(
                        "invalid_value",
                        "/expected_fingerprint",
                        "Add has no fingerprint",
                    ).bind_edit(raw)
                if key in exclusions_by_key:
                    raise StagingFailure(
                        "duplicate", "/object_id", "Exclusion already exists"
                    ).bind_edit(raw)
                held_room = next(
                    (
                        hold
                        for hold in inventory_snapshot.holds
                        if hold.object_kind == "room"
                        and (
                            room_derivation_key(rooms_by_id[hold.object_id])
                            if hold.object_id in rooms_by_id
                            else area_by_room_id.get(hold.object_id)
                        )
                        == key
                    ),
                    None,
                )
                if held_room is not None and not any(
                    edit.get("owner_layer") == "layer2"
                    and edit.get("object_kind") == "reconciliation_hold"
                    and edit.get("object_id") == f"room:{held_room.object_id}"
                    and edit.get("operation") == "remove"
                    for edit in edits
                    if isinstance(edit, dict)
                ):
                    raise StagingFailure("conflict", "/object_id", "Remove the hold too").bind_edit(
                        raw
                    )
                exclusion = DerivationExclusion(key)
                exclusions_by_key[key] = exclusion
                changes.append(
                    object_diff(layer, kind, object_id, operation, {}, asdict(exclusion))
                )
            else:
                if raw["payload"] is not None:
                    raise StagingFailure(
                        "invalid_value",
                        "/payload",
                        "Remove edit must have a null payload",
                    ).bind_edit(raw)
                previous_exclusion = next(
                    (
                        item
                        for item in inventory_snapshot.exclusions
                        if f"{item.key.source}:{item.key.source_id}" == object_id
                    ),
                    None,
                )
                if previous_exclusion is None:
                    raise StagingFailure(
                        "unknown_reference", "/object_id", "Exclusion is absent"
                    ).bind_edit(raw)
                if raw["expected_fingerprint"] != object_definition_fingerprint(
                    kind, previous_exclusion
                ):
                    raise StagingFailure(
                        "conflict",
                        "/expected_fingerprint",
                        "Exclusion fingerprint is stale",
                    ).bind_edit(raw)
                exclusions_by_key.pop(previous_exclusion.key)
                changes.append(
                    object_diff(layer, kind, object_id, operation, asdict(previous_exclusion), {})
                )
            continue
        if (layer, kind) == ("layer2", "reconciliation_hold"):
            previous_hold = _remove_reconciliation_hold(raw, inventory_snapshot.holds)
            removed_holds.add(object_id)
            changes.append(
                object_diff(layer, kind, object_id, operation, asdict(previous_hold), {})
            )
            continue
        if layer == "layer2" and kind == "room":
            if operation in ("add", "remove"):
                raise StagingFailure(
                    "conflict", "/object_kind", "A Room is derived from the HA snapshot"
                ).bind_edit(raw)
            previous_room = rooms_by_id.get(object_id)
            _reject_held_room_replace(inventory_snapshot.holds, object_id, raw)
            if previous_room is None:
                raise StagingFailure("unknown_reference", "/object_id", "Room is absent").bind_edit(
                    raw
                )
            if raw["expected_fingerprint"] != object_definition_fingerprint("room", previous_room):
                raise StagingFailure(
                    "conflict",
                    "/expected_fingerprint",
                    "Room definition fingerprint is stale",
                ).bind_edit(raw)
            try:
                replacement_room = cast(Room, decode_layer2_definition("room", raw["payload"]))
            except StagingFailure as failure:
                raise failure.bind_edit(raw) from failure
            before_room = encode_layer2_definition("room", previous_room)
            after_room = encode_layer2_definition("room", replacement_room)
            for field in before_room:
                if (
                    field not in ("display_name", "floor", "enclosure")
                    and before_room[field] != after_room[field]
                ):
                    raise StagingFailure(
                        "unsupported",
                        "/" + field,
                        "Only Room presentation and placement are editable",
                    ).bind_edit(raw)
            key = room_derivation_key(previous_room)
            updated_answer = _record_room_changes(
                key, answers_by_key.get(key), previous_room, replacement_room
            )
            if updated_answer is not None:
                answers_by_key[key] = updated_answer
            else:
                answers_by_key.pop(key, None)
            rooms_by_id[object_id] = replacement_room
            changes.append(object_diff(layer, kind, object_id, operation, before_room, after_room))
            continue
        if kind == "actuator_defaults":
            if object_id != "actuator_defaults":
                raise StagingFailure(
                    "unsupported",
                    "/object_id",
                    "Actuator defaults use the singleton id",
                ).bind_edit(raw)
            if operation == "rename":
                raise StagingFailure(
                    "unsupported",
                    "/object_id",
                    "Actuator defaults use the singleton id",
                ).bind_edit(raw)
            previous_default = actuator_defaults
            if operation == "add":
                if raw["expected_fingerprint"] is not None:
                    raise StagingFailure(
                        "invalid_value",
                        "/expected_fingerprint",
                        "Add has no fingerprint",
                    ).bind_edit(raw)
                if previous_default is not None:
                    raise StagingFailure(
                        "duplicate", "/object_id", "Actuator defaults already authored"
                    ).bind_edit(raw)
            else:
                if previous_default is None:
                    raise StagingFailure(
                        "unknown_reference",
                        "/object_id",
                        "Actuator defaults are not authored",
                    ).bind_edit(raw)
                if raw["expected_fingerprint"] != object_definition_fingerprint(
                    kind, previous_default
                ):
                    raise StagingFailure(
                        "conflict",
                        "/expected_fingerprint",
                        "Actuator defaults are stale",
                    ).bind_edit(raw)
            if operation == "remove":
                if raw["payload"] is not None:
                    raise StagingFailure(
                        "invalid_value", "/payload", "Remove has no payload"
                    ).bind_edit(raw)
                actuator_defaults = None
            else:
                try:
                    actuator_defaults = cast(
                        ActuatorDefaults, decode_layer2_definition(kind, raw["payload"])
                    )
                except StagingFailure as failure:
                    raise failure.bind_edit(raw) from failure
            changes.append(
                object_diff(
                    layer,
                    kind,
                    object_id,
                    operation,
                    {}
                    if previous_default is None
                    else encode_layer2_definition(kind, previous_default),
                    {}
                    if actuator_defaults is None
                    else encode_layer2_definition(kind, actuator_defaults),
                )
            )
            continue
        if layer == "layer6":
            if operation not in ("add", "replace", "remove"):
                raise StagingFailure(
                    "unsupported", "/operation", "Unsupported recipient operation"
                ).bind_edit(raw)
            previous_recipient = recipients_by_id.get(object_id)
            if operation == "add":
                if raw["expected_fingerprint"] is not None:
                    raise StagingFailure(
                        "invalid_value",
                        "/expected_fingerprint",
                        "Add has no fingerprint",
                    ).bind_edit(raw)
                if previous_recipient is not None:
                    raise StagingFailure(
                        "duplicate", "/recipient_id", "Recipient already exists"
                    ).bind_edit(raw)
            else:
                if previous_recipient is None:
                    raise StagingFailure(
                        "unknown_reference", "/object_id", "Recipient is absent"
                    ).bind_edit(raw)
                if raw["expected_fingerprint"] != object_definition_fingerprint(
                    "recipient", previous_recipient
                ):
                    raise StagingFailure(
                        "conflict",
                        "/expected_fingerprint",
                        "Recipient definition is stale",
                    ).bind_edit(raw)
            if operation == "remove":
                if raw["payload"] is not None:
                    raise StagingFailure(
                        "invalid_value", "/payload", "Remove has no payload"
                    ).bind_edit(raw)
                replacement_recipient = None
            else:
                replacement_recipient = decode_recipient(raw["payload"], object_id)
            layer6_edits.append(raw)
            changes.append(
                object_diff(
                    layer,
                    kind,
                    object_id,
                    operation,
                    {} if previous_recipient is None else asdict(previous_recipient),
                    {} if replacement_recipient is None else asdict(replacement_recipient),
                )
            )
            continue
        if (
            layer == "layer2"
            and kind == "fusion_rule"
            and (
                object_id in active.registry.generated_ids
                or operation == "add"
                and is_core_generated_fusion_id(object_id)
            )
        ):
            if operation == "add":
                raise StagingFailure(
                    "conflict", "/fusion_id", "Core-generated rule id is reserved"
                ).bind_edit(raw)
            if operation == "remove":
                raise StagingFailure(
                    "conflict", None, "Core-generated rule cannot be removed"
                ).bind_edit(raw)
            previous_generated = active.registry.fusions.by_id[object_id]
            if raw["expected_fingerprint"] != object_definition_fingerprint(
                "fusion_rule", previous_generated
            ):
                raise StagingFailure(
                    "conflict",
                    "/expected_fingerprint",
                    "Successor edit has a stale object fingerprint",
                ).bind_edit(raw)
            try:
                replacement_generated = _physical_fusion(raw["payload"])
            except StagingFailure as failure:
                raise failure.bind_edit(raw) from failure
            before_generated = encode_layer2_definition("fusion_rule", previous_generated)
            after_generated = encode_layer2_definition("fusion_rule", replacement_generated)
            for field in before_generated:
                if field != "stability" and before_generated[field] != after_generated[field]:
                    raise StagingFailure(
                        "unsupported",
                        "/" + field,
                        "Only generated rule stability is editable",
                    ).bind_edit(raw)
            if not isinstance(replacement_generated.stability, Stability):
                raise StagingFailure(
                    "unsupported", "/stability", "Generated rule needs Stability"
                ).bind_edit(raw)
            if replacement_generated.stability == generated_stability_default(object_id):
                generated_stability.pop(object_id, None)
            else:
                generated_stability[object_id] = replacement_generated.stability
            changes.append(
                object_diff(layer, kind, object_id, operation, before_generated, after_generated)
            )
            continue
        if layer5_add:
            if operation not in (
                ("add", "replace", "rename", "remove")
                if kind == "reaction"
                else ("add", "replace", "remove")
            ):
                raise StagingFailure(
                    "unsupported",
                    "/operation",
                    "Unsupported Layer-5 successor operation",
                ).bind_edit(raw)
            previous_layer5 = layer5_objects[kind].get(object_id)
            if operation == "add":
                if raw["expected_fingerprint"] is not None:
                    raise StagingFailure(
                        "invalid_value", None, "An add has no expected fingerprint"
                    ).bind_edit(raw)
                if previous_layer5 is not None:
                    raise StagingFailure(
                        "duplicate", None, "Definition id already exists in the base"
                    ).bind_edit(raw)
            else:
                if previous_layer5 is None:
                    raise StagingFailure(
                        "unknown_reference",
                        "/object_id",
                        "Reaction is absent from the base",
                    ).bind_edit(raw)
                if raw["expected_fingerprint"] != object_definition_fingerprint(
                    kind, previous_layer5
                ):
                    raise StagingFailure(
                        "conflict",
                        "/expected_fingerprint",
                        "Reaction definition is stale",
                    ).bind_edit(raw)
            if operation == "remove" and raw["payload"] is not None:
                raise StagingFailure(
                    "invalid_value", "/payload", "Reaction removal has no payload"
                ).bind_edit(raw)
            if operation != "remove" and type(raw["payload"]) is not dict:
                raise StagingFailure(
                    "invalid_type", None, "Layer-5 edit payload needs an object"
                ).bind_edit(raw)
            if operation == "rename" and raw["payload"].keys() != {
                "display_name",
                "group_label",
            }:
                raise StagingFailure(
                    "required",
                    "/payload",
                    "Reaction rename needs both presentation fields",
                ).bind_edit(raw)
            layer5_edits.append(raw)
            before_layer5 = (
                {} if previous_layer5 is None else encode_layer5_definition(kind, previous_layer5)
            )
            if operation == "rename":
                before_layer5 = {key: before_layer5[key] for key in ("display_name", "group_label")}
            payload = {} if operation == "remove" else cast(dict[str, object], raw["payload"])
            changes.append(object_diff(layer, kind, object_id, operation, before_layer5, payload))
            continue
        inventory = cast(
            dict[str, object],
            {
                "zone": zones_by_id,
                "opening": openings_by_id,
                "sensor": sensors_by_id,
                "fusion_rule": fusions_by_id,
                "actuator": actuators_by_id,
                "person": persons_by_id,
            }[kind],
        )
        previous = inventory.get(object_id)
        replacement: object | None
        if operation == "add":
            if raw["expected_fingerprint"] is not None:
                raise StagingFailure(
                    "invalid_value", None, "An add has no expected fingerprint"
                ).bind_edit(raw)
        elif previous is None:
            raise StagingFailure(
                "unknown_reference",
                "/object_id",
                "Successor edit targets an absent object",
            ).bind_edit(raw)
        if operation != "add":
            if raw["expected_fingerprint"] != object_definition_fingerprint(kind, previous):
                raise StagingFailure(
                    "conflict",
                    "/expected_fingerprint",
                    "Successor edit has a stale object fingerprint",
                ).bind_edit(raw)
        if operation in ("add", "replace"):
            try:
                replacement = {
                    "zone": _zone,
                    "opening": _opening,
                    "sensor": _sensor,
                    "fusion_rule": _physical_fusion,
                    "actuator": _actuator,
                    "person": _person,
                }[kind](raw["payload"])
                id_field = {
                    "zone": "zone_id",
                    "opening": "opening_id",
                    "sensor": "sensor_id",
                    "fusion_rule": "fusion_id",
                    "actuator": "actuator_id",
                    "person": "ha_person_id",
                }[kind]
                if getattr(replacement, id_field) != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/" + id_field,
                        "Edit id differs from its definition",
                    )
                if operation == "add" and previous is not None:
                    raise StagingFailure(
                        "duplicate",
                        None if kind == "actuator" else "/" + id_field,
                        "Definition id already exists in the base",
                    )
            except StagingFailure as failure:
                raise failure.bind_edit(raw) from failure
        else:
            replacement = None
            if raw["payload"] is not None:
                raise StagingFailure(
                    "invalid_value", "/payload", "Remove edit must have a null payload"
                ).bind_edit(raw)
        if kind == "person" and object_id in consent_authority_person_ids:
            authority_failure = consent_authority_person_failure(
                cast(Person, previous), cast(Person | None, replacement)
            )
            if authority_failure is not None:
                raise authority_failure.bind_edit(raw)
        if replacement is None:
            del inventory[object_id]
        else:
            inventory[object_id] = replacement
        before = {} if previous is None else encode_layer2_definition(kind, previous)
        after = {} if replacement is None else encode_layer2_definition(kind, replacement)
        changes.append(object_diff(layer, kind, object_id, operation, before, after))
    canonical_keys = sorted(set(keys))
    if keys != canonical_keys:
        offending = next(
            index
            for index, key in enumerate(keys)
            if index >= len(canonical_keys) or key != canonical_keys[index]
        )
        raise StagingFailure(
            "duplicate",
            "/recipient_id"
            if keys[offending][0:2] == ("layer6", "recipient") and keys.count(keys[offending]) > 1
            else None,
            "Successor edits need canonical unique order",
        ).bind_edit(edits[offending])
    definitions = RegistryDefinitions(
        tuple(rooms_by_id.values()),
        tuple(zones_by_id.values()),
        spatial.zone_roles,
        tuple(openings_by_id.values()),
        tuple(persons_by_id.values()),
        tuple(sensors_by_id.values()),
        tuple(fusions_by_id.values()),
        tuple(actuators_by_id.values()),
        context.calendar_sources,
        context.guest_stay_defaults,
        generated_stability,
        tuple(
            source
            for source in context.person_sources
            if source.ha_person_id in persons_by_id
            and not any(
                edit["owner_layer"] == "layer2"
                and edit["object_kind"] == "person"
                and edit["object_id"] == source.ha_person_id
                and edit["operation"] in ("add", "replace")
                for edit in edits
            )
        ),
        actuator_defaults,
        inventory_snapshot.snapshot,
        tuple(
            sorted(
                answers_by_key.values(),
                key=lambda answer: (answer.key.source, answer.key.source_id),
            )
        ),
        tuple(
            hold
            for hold in inventory_snapshot.holds
            if f"{hold.object_kind}:{hold.object_id}" not in removed_holds
        ),
        tuple(
            exclusions_by_key[key]
            for key in sorted(exclusions_by_key, key=lambda key: (key.source, key.source_id))
        ),
    )
    if any(edit["object_kind"] == "derivation_exclusion" for edit in edits):
        candidate_rooms = stage_rooms(
            definitions.rooms,
            inventory=definitions.inventory_snapshot,
            answers=definitions.derivation_answers,
            holds=definitions.reconciliation_holds,
            exclusions=definitions.derivation_exclusions,
        ).by_id
        changes = _merge_room_diffs(changes, active.registry.rooms.by_id, candidate_rooms)
    digest = fingerprint_change_set(change_set)
    return DecodedChangeSet(
        "layer2-" + digest,
        definitions,
        tuple(changes),
        tuple(layer5_edits),
        tuple(layer6_edits),
    )
