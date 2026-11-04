"""Stage the first direct routine bundle against one composed candidate."""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from ..contracts.location import Location
from ..contracts.timing import LearnedWindow, Window
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord, stage_layer_record
from .light_state_translation import light_delay_permission, translate_light_state
from .reaction_descriptors import ROUTINE_ACTUATION_BUNDLE
from .registry_candidate import RegistryCandidate
from .semantic_static_candidate import StagedSemanticStaticCandidate

_PROFILE_FIELDS = frozenset({"subject", "bindings"})
_REACTION_FIELDS = frozenset(
    {
        "reaction_descriptor_id",
        "reaction_descriptor_version",
        "subject",
        "trigger",
        "canonical_envelope",
        "bundle",
        "guard_profile_id",
        "timing_path_id",
        "maximum_delay_seconds",
    }
)
_DELAYED_REACTION_FIELDS = _REACTION_FIELDS | frozenset(
    {"minimum_delay_seconds", "seed_delay_seconds"}
)
_TRIGGER_FIELDS = frozenset({"kind", "fact_type", "where", "from_value", "to_value"})
_MEMBER_FIELDS = frozenset({"actuator_id", "controlled_channel", "action_intent", "parameters"})
_OCCUPANCY_BINDING = {
    "capability_id": "occupancy",
    "version": "1",
    "fact_type": "occupancy",
    "where": {"scope": "casa", "room_id": None},
    "pass_value": "present",
}


def _record(value: object, fields: frozenset[str], label: str) -> dict[str, object]:
    if type(value) is not dict or value.keys() != fields:
        raise ValueError(f"{label} needs its complete field set")
    return cast(dict[str, object], value)


def _room(value: object, label: str) -> Location:
    row = _record(value, frozenset({"scope", "room_id"}), label)
    if row["scope"] != "room" or type(row["room_id"]) is not str:
        raise ValueError(f"{label} must name one Room")
    return Location("room", room_id=row["room_id"])


@dataclass(frozen=True, slots=True)
class StagedRoutineReactions:
    record: StagedLayerRecord
    reaction_ids: tuple[str, ...]


def stage_routine_reactions(
    edits: tuple[dict[str, object], ...],
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
) -> StagedRoutineReactions:
    """Validate first-install Layer-5 edits and archive their compiled plans."""
    if not edits:
        from ..storage.empty_layer_generation import stage_empty_layer_generation

        return StagedRoutineReactions(stage_empty_layer_generation("layer5"), ())
    profiles: dict[str, tuple[Location, dict[str, object]]] = {}
    reactions: list[dict[str, object]] = []
    claims = {(claim.fact_type, claim.where.key) for claim in semantic.state_claims}
    for edit in edits:
        kind = edit["object_kind"]
        object_id = cast(str, edit["object_id"])
        if kind == "guard_profile":
            row = _record(edit["payload"], _PROFILE_FIELDS, "Guard profile")
            subject = _room(row["subject"], "Guard profile subject")
            if subject.room_id not in registry.rooms.by_id:
                raise ValueError("Guard profile Room is not staged")
            bindings = row["bindings"]
            if type(bindings) is not list or bindings != [_OCCUPANCY_BINDING]:
                raise ValueError("Routine guard profile needs the exact casa occupancy binding")
            if ("occupancy", ("casa",)) not in claims:
                raise ValueError("Routine occupancy guard needs a staged casa occupancy claim")
            profiles[object_id] = (subject, row)
        elif kind == "reaction":
            reactions.append(edit)
    definitions: list[dict[str, object]] = []
    for edit in reactions:
        reaction_id = cast(str, edit["object_id"])
        payload = edit["payload"]
        row = _record(
            payload,
            _DELAYED_REACTION_FIELDS
            if isinstance(payload, dict) and payload.get("timing_path_id") is not None
            else _REACTION_FIELDS,
            "Direct routine Reaction",
        )
        if (row["reaction_descriptor_id"], row["reaction_descriptor_version"]) != (
            ROUTINE_ACTUATION_BUNDLE.reaction_descriptor_id,
            ROUTINE_ACTUATION_BUNDLE.version,
        ):
            raise ValueError("Unsupported direct Reaction descriptor")
        subject = _room(row["subject"], "Reaction subject")
        if subject.room_id not in registry.rooms.by_id:
            raise ValueError("Reaction Room is not staged")
        profile_id = row["guard_profile_id"]
        if type(profile_id) is not str or profile_id not in profiles:
            raise ValueError("Routine Reaction needs a staged guard profile")
        if profiles[profile_id][0] != subject:
            raise ValueError("Routine guard profile subject differs from Reaction")
        if row["canonical_envelope"] != ROUTINE_ACTUATION_BUNDLE.permitted_direct_envelope:
            raise ValueError("Routine needs the zero-axis empty-key envelope")
        trigger = _record(row["trigger"], _TRIGGER_FIELDS, "Routine trigger")
        trigger_where = _room(trigger["where"], "Routine trigger Location")
        if (
            trigger["kind"] != "state_transition"
            or trigger["fact_type"] != "occupancy"
            or trigger_where != subject
            or (trigger["from_value"], trigger["to_value"])
            not in (("present", "absent"), ("absent", "present"))
            or ("occupancy", subject.key) not in claims
        ):
            raise ValueError("Routine trigger needs a staged room occupancy transition")
        members = row["bundle"]
        if (
            type(members) is not list
            or not 1 <= len(members) <= ROUTINE_ACTUATION_BUNDLE.max_actuation_members
        ):
            raise ValueError("Routine bundle needs between one and eight members")
        path = row["timing_path_id"]
        maximum = row["maximum_delay_seconds"]
        if path is None:
            if maximum is not None:
                raise ValueError("Immediate routine cannot declare a delay maximum")
        elif (
            path not in ROUTINE_ACTUATION_BUNDLE.delay_timer_paths
            or len(members) != 1
            or (trigger["from_value"], trigger["to_value"]) != ("present", "absent")
            or type(maximum) not in (int, float)
        ):
            raise ValueError("Invalid room-vacancy delay configuration")
        if path is not None:
            minimum = row["minimum_delay_seconds"]
            seed = row["seed_delay_seconds"]
            if type(minimum) not in (int, float) or type(seed) not in (int, float):
                raise ValueError("Room-vacancy delay needs numeric minimum and seed")
            window = LearnedWindow(
                Window(cast(float, seed)),
                "occupancy",
                subject,
                Window(cast(float, minimum)),
                Window(cast(float, maximum)),
            )
            if window.minimum.seconds < 60 or any(
                not (value.seconds * 1000).is_integer()
                for value in (window.minimum, window.seed, window.maximum)
            ):
                raise ValueError("Room-vacancy delay needs whole milliseconds and 60s minimum")
        compiled: list[dict[str, object]] = []
        for raw_member in members:
            member = _record(raw_member, _MEMBER_FIELDS, "Routine member")
            actuator_id = member["actuator_id"]
            if type(actuator_id) is not str or actuator_id not in registry.actuators.by_id:
                raise ValueError("Routine member needs a staged Actuator")
            actuator = registry.actuators.by_id[actuator_id]
            if actuator.where != subject or actuator.hold_duration is None:
                raise ValueError("Routine Actuator needs the same Room and a hold duration")
            channel_id = member["controlled_channel"]
            channel = next(
                (item for item in actuator.channels if item.controlled_channel == channel_id),
                None,
            )
            if channel is None:
                raise ValueError("Routine member needs a staged channel")
            parameters = _record(member["parameters"], frozenset({"power"}), "Light target")
            if type(parameters["power"]) is not bool:
                raise ValueError("Light-state target power must be boolean")
            translated = translate_light_state(
                cast(str, member["action_intent"]),
                channel.channel_kind,
                channel.actuation_adapter_id,
                parameters["power"],
            )
            permission = (
                None
                if path is None
                else light_delay_permission(
                    translated,
                    timing_path_id=path,
                    maximum_seconds=cast(float, maximum),
                )
            )
            compiled.append(
                {
                    "member": member,
                    "target_contract_id": translated.target_contract_id,
                    "target": translated.values,
                    "targeted_facets": translated.targeted_facets,
                    "expected_channel_state": translated.expected_channel_state,
                    "delay_permission_id": permission,
                }
            )
        profile_fingerprint = sha256(canonical_json_bytes(profiles[profile_id][1])).hexdigest()
        definition: dict[str, object] = {
            "reaction_id": reaction_id,
            "configuration": row,
            "compiled_bundle": compiled,
            "guard_profile_definition_fingerprint": profile_fingerprint,
            "execution_mode": "notification_only",
        }
        definition["plan_fingerprint"] = sha256(canonical_json_bytes(definition)).hexdigest()
        definitions.append(definition)
    archive = {
        "layer": "layer5",
        "definitions": definitions,
        "guard_profiles": [
            {"guard_profile_id": profile_id, "definition": definition}
            for profile_id, (_, definition) in sorted(profiles.items())
        ],
    }
    fingerprint = sha256(canonical_json_bytes(archive)).hexdigest()
    ref = LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint)
    return StagedRoutineReactions(
        stage_layer_record(ref, archive),
        tuple(cast(str, item["reaction_id"]) for item in definitions),
    )


def restage_routine_reactions(
    stored: StoredLayerDefinition,
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
) -> StagedRoutineReactions:
    """Recompile stored direct plans under the current frozen core contracts."""
    from ..storage.empty_layer_generation import stage_empty_layer_generation

    empty = stage_empty_layer_generation("layer5")
    if stored.ref == empty.ref and stored.definition_bytes == empty.definition_bytes:
        return StagedRoutineReactions(empty, ())
    raw = json.loads(stored.definition_bytes)
    if canonical_json_bytes(raw) != stored.definition_bytes:
        raise ValueError("Layer-5 archive is not canonical")
    root = _record(raw, frozenset({"layer", "definitions", "guard_profiles"}), "Layer-5 archive")
    if (
        root["layer"] != "layer5"
        or type(root["definitions"]) is not list
        or type(root["guard_profiles"]) is not list
    ):
        raise ValueError("Layer-5 archive has invalid definitions")
    edits: list[dict[str, object]] = []
    for item in root["guard_profiles"]:
        profile = _record(
            item, frozenset({"guard_profile_id", "definition"}), "Stored guard profile"
        )
        edits.append(
            {
                "object_kind": "guard_profile",
                "object_id": profile["guard_profile_id"],
                "payload": profile["definition"],
            }
        )
    for item in root["definitions"]:
        definition = _record(
            item,
            frozenset(
                {
                    "reaction_id",
                    "configuration",
                    "compiled_bundle",
                    "guard_profile_definition_fingerprint",
                    "execution_mode",
                    "plan_fingerprint",
                }
            ),
            "Stored routine Reaction",
        )
        edits.append(
            {
                "object_kind": "reaction",
                "object_id": definition["reaction_id"],
                "payload": definition["configuration"],
            }
        )
    result = stage_routine_reactions(tuple(edits), registry, semantic)
    if result.record.ref != stored.ref or result.record.definition_bytes != stored.definition_bytes:
        raise ValueError("Stored Layer-5 Reaction differs from current core staging")
    return result
