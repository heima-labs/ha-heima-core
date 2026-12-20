"""Derive Room goal device needs from registered contracts and a HA snapshot."""

from typing import cast

from ..contracts.location import Location
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from .configuration_suggestions import ConfigurationSuggestion, SuggestionGeneration
from .fusion_staging import FormulaStrategy
from .light_state_translation import core_translation_pairs
from .reaction_descriptors import (
    REGISTERED_REACTION_DESCRIPTORS,
    GoalPreset,
    RegisteredReactionDescriptor,
    preset_member_variant,
)
from .reaction_guard_capabilities import (
    AMBIENT_DARK_BINDING_VERSION,
    AMBIENT_DARK_PARAMETERS,
    AMBIENT_DARK_STRATEGY_ID,
    public_default_guard_binding,
    routine_required_capabilities,
)
from .suggestion_snapshot import SuggestionHASnapshot

_OCCUPANCY_TEMPLATE = "layer2.occupancy_evidence"


def _room_subject(room_id: str) -> dict[str, object]:
    return {"scope": "room", "room_id": room_id, "zone_id": None, "room_ids": None}


def _next_id(base: str, taken: set[str]) -> str:
    value = base
    suffix = 2
    while value in taken:
        value = f"{base}_{suffix}"
        suffix += 1
    return value


def _preset_binding(
    capability: str, definitions: SuggestionGeneration, room_id: str
) -> dict[str, object] | None:
    if capability != "ambient_dark":
        return None
    subject = Location("room", room_id=room_id)
    casa = Location("casa")
    sensor_sources = {(sensor.fact_type, sensor.where) for sensor in definitions.sensors}
    matches: list[dict[str, object]] = []
    for rule in definitions.fusions:
        if rule.where not in (subject, casa):
            continue
        if not isinstance(rule.strategy, FormulaStrategy):
            continue
        if rule.strategy.formula_id != AMBIENT_DARK_STRATEGY_ID:
            continue
        config = cast(dict[str, object], rule.strategy.configuration)
        if config.get("direction") != AMBIENT_DARK_PARAMETERS["direction"]:
            continue
        source = rule.inputs[0]
        if (source.fact_type, source.where) not in sensor_sources:
            continue
        source_unit = config.get("source_unit")
        if source_unit != "lx":
            if (source.fact_type, source.where, source_unit) != (
                "external.solar_elevation",
                casa,
                "rad",
            ):
                continue
        matches.append(
            {
                "capability": {
                    "capability_id": capability,
                    "version": AMBIENT_DARK_BINDING_VERSION,
                },
                "canonical_binding": {
                    "fact_type": rule.produces,
                    "where": {
                        "scope": rule.where.scope,
                        "room_id": rule.where.room_id,
                        "zone_id": rule.where.zone_id,
                        "room_ids": None,
                    },
                },
            }
        )
    return matches[0] if len(matches) == 1 else None


def _resolved_goal_configuration(
    descriptor: RegisteredReactionDescriptor,
    preset: GoalPreset | None,
    definitions: SuggestionGeneration,
    room_id: str,
    reaction_ids: set[str],
    guard_profiles: tuple[dict[str, object], ...],
) -> dict[str, object]:
    subject = _room_subject(room_id)
    room_profiles = [profile for profile in guard_profiles if profile.get("subject") == subject]
    profile_ids = {cast(str, profile["guard_profile_id"]) for profile in guard_profiles}
    profile_id = (
        cast(str, room_profiles[0]["guard_profile_id"])
        if len(room_profiles) == 1
        else _next_id(f"{room_id}_guards", profile_ids)
    )
    bundle: list[dict[str, object]] | None = None
    trigger: dict[str, object] | None = None
    if preset is not None:
        trigger = {**preset.trigger, "where": subject}
        bundle = []
        for member in preset.members:
            pairs = core_translation_pairs(member.action_intent)
            choices = [
                (actuator.actuator_id, channel.controlled_channel)
                for actuator in definitions.actuators
                if actuator.where == Location("room", room_id=room_id)
                for channel in actuator.channels
                if (channel.channel_kind, channel.actuation_adapter_id) in pairs
            ]
            actuator_id, channel = choices[0] if len(choices) == 1 else ("", "on_off")
            bundle.append(
                {
                    "actuator_id": actuator_id,
                    "controlled_channel": channel,
                    "action_intent": member.action_intent,
                    "parameters": dict(member.parameters),
                }
            )
    reaction_id = _next_id(
        f"{room_id}_{descriptor.reaction_descriptor_id.replace('.', '_')}", reaction_ids
    )
    return {
        "reaction_id": reaction_id,
        "reaction_descriptor_id": descriptor.reaction_descriptor_id,
        "reaction_descriptor_version": descriptor.version,
        "relation_profile": None,
        "display_name": None,
        "group_label": None,
        "subject": subject,
        "canonical_descriptor_configuration": {
            "trigger": trigger,
            "canonical_envelope": descriptor.permitted_direct_envelope,
            "bundle": bundle,
            "guard_profile_id": profile_id,
            "timing_path_id": None,
            "maximum_delay_seconds": None,
        },
    }


def _key(suggestion: ConfigurationSuggestion) -> dict[str, str]:
    return {"source": suggestion.key.source, "source_id": suggestion.key.source_id}


def _channel_need(
    action_intent: str,
    definitions: SuggestionGeneration,
    suggestions: tuple[ConfigurationSuggestion, ...],
    snapshot: SuggestionHASnapshot,
    room_id: str,
) -> dict[str, object] | None:
    pairs = core_translation_pairs(action_intent)
    rows = tuple(
        row
        for row in INITIAL_CORE_CHANNEL_BINDINGS
        if (row.channel_kind, row.actuation_adapter_id) in pairs
    )
    if not rows:
        return None
    adapters = {row.actuation_adapter_id for row in rows}
    met = any(
        actuator.where.scope == "room"
        and actuator.where.room_id == room_id
        and any(
            (channel.channel_kind, channel.actuation_adapter_id) in pairs
            for channel in actuator.channels
        )
        for actuator in definitions.actuators
    )
    offered = [
        _key(item)
        for item in suggestions
        if item.room_id == room_id
        and item.key.source == "actuator_entity"
        and item.template_id in {f"layer2.channel.{adapter}" for adapter in adapters}
    ]
    rooms_by_area = {
        room.ha_area_id: room.room_id for room in definitions.rooms if room.ha_area_id is not None
    }
    devices = {device.device_id: device for device in snapshot.devices}
    used_entities = {actuator.entity_id for actuator in definitions.actuators}
    templates: set[str] = set()
    for entity in snapshot.entities:
        if not entity.suggestible or entity.entity_id in used_entities:
            continue
        device = None if entity.device_id is None else devices.get(entity.device_id)
        linked_room = (None if entity.area_id is None else rooms_by_area.get(entity.area_id)) or (
            None if device is None or device.area_id is None else rooms_by_area.get(device.area_id)
        )
        if linked_room != room_id:
            continue
        templates.update(
            f"layer2.channel.{row.actuation_adapter_id}"
            for row in rows
            if row.suggestion_match == "review_required" and entity.domain in row.ha_domains
        )
    return {
        "kind": "channel",
        "met": met,
        "suggestion_keys": offered,
        "template_ids": sorted(templates),
        "actuation_adapter_ids": sorted(adapters),
    }


def _occupancy_need(
    definitions: SuggestionGeneration,
    suggestions: tuple[ConfigurationSuggestion, ...],
    room_id: str,
) -> dict[str, object]:
    return {
        "kind": "generated_producer",
        "met": any(
            sensor.where.scope == "room"
            and sensor.where.room_id == room_id
            and sensor.fact_type.startswith("occupancy.evidence.")
            for sensor in definitions.sensors
        ),
        "suggestion_keys": [
            _key(item)
            for item in suggestions
            if item.room_id == room_id
            and item.key.source == "discovery_entity"
            and item.template_id == _OCCUPANCY_TEMPLATE
        ],
        "template_ids": [_OCCUPANCY_TEMPLATE],
        "fact_ref": {
            "fact_type": "occupancy.physical",
            "where": {"scope": "room", "room_id": room_id, "zone_id": None, "room_ids": None},
            "previous_cycle": False,
        },
    }


def derive_goal_device_needs(
    definitions: SuggestionGeneration,
    layer5_edits: tuple[dict[str, object], ...],
    suggestions: tuple[ConfigurationSuggestion, ...],
    snapshot: SuggestionHASnapshot,
    room_id: str,
    *,
    reaction_ids: set[str] | None = None,
    guard_profiles: tuple[dict[str, object], ...] = (),
) -> tuple[list[dict[str, object]] | None, list[dict[str, object]]]:
    """Return offered descriptor goals and current needs of pending Reaction adds."""
    if room_id not in {room.room_id for room in definitions.rooms}:
        return None, []
    goals: list[dict[str, object]] = []
    for descriptor in sorted(
        REGISTERED_REACTION_DESCRIPTORS, key=lambda item: item.reaction_descriptor_id
    ):
        if "admin_direct" not in descriptor.authoring_modes:
            continue
        needs = [
            need
            for intent in descriptor.legal_action_intents
            if (need := _channel_need(intent, definitions, suggestions, snapshot, room_id))
            is not None
        ]
        if not any(
            cast(bool, need["met"]) or bool(need["suggestion_keys"]) or bool(need["template_ids"])
            for need in needs
        ):
            continue
        presets: tuple[GoalPreset | None, ...] = descriptor.goal_presets
        if not presets:
            presets = (None,)
        for preset in presets:
            variants = (
                tuple(preset_member_variant(member) for member in preset.members)
                if preset is not None
                else ()
            )
            preset_needs = (
                [*needs]
                if preset is None
                else [
                    need
                    for member in preset.members
                    if (
                        need := _channel_need(
                            member.action_intent, definitions, suggestions, snapshot, room_id
                        )
                    )
                    is not None
                ]
            )
            if preset is not None:
                if preset.trigger.get("fact_type") == "occupancy":
                    preset_needs.append(_occupancy_need(definitions, suggestions, room_id))
            goals.append(
                {
                    "reaction_descriptor_id": descriptor.reaction_descriptor_id,
                    "version": descriptor.version,
                    "preset_id": None if preset is None else preset.preset_id,
                    "label_key": (
                        descriptor.label_key
                        if preset is None
                        else f"goal_preset.{descriptor.reaction_descriptor_id}.{preset.preset_id}"
                    ),
                    "needs": preset_needs,
                    "required_guard_bindings": [
                        binding
                        for capability in routine_required_capabilities(variants)
                        if (binding := public_default_guard_binding(capability)) is not None
                    ],
                    "preset_guard_bindings": [
                        {
                            "capability": {
                                "capability_id": ref.capability_id,
                                "version": ref.version,
                            },
                            "binding": _preset_binding(ref.capability_id, definitions, room_id),
                        }
                        for ref in sorted(
                            preset.guard_capabilities, key=lambda item: item.capability_id
                        )
                    ]
                    if preset is not None
                    else [],
                    "configuration": _resolved_goal_configuration(
                        descriptor,
                        preset,
                        definitions,
                        room_id,
                        set() if reaction_ids is None else reaction_ids,
                        guard_profiles,
                    ),
                }
            )
    staged: list[dict[str, object]] = []
    for edit in layer5_edits:
        if edit["object_kind"] != "reaction" or edit["operation"] != "add":
            continue
        payload = cast(dict[str, object], edit["payload"])
        subject = payload.get("subject")
        if (
            not isinstance(subject, dict)
            or subject.get("scope") != "room"
            or subject.get("room_id") != room_id
        ):
            continue
        config = payload.get("canonical_descriptor_configuration")
        needs = []
        if isinstance(config, dict):
            bundle = config.get("bundle")
            if isinstance(bundle, list):
                for member in bundle:
                    if not isinstance(member, dict):
                        continue
                    intent = member.get("action_intent")
                    if not isinstance(intent, str):
                        continue
                    need = _channel_need(intent, definitions, suggestions, snapshot, room_id)
                    if need is not None:
                        needs.append(need)
            trigger = config.get("trigger")
            if isinstance(trigger, dict) and trigger.get("fact_type") in (
                "occupancy",
                "occupancy.physical",
            ):
                needs.append(_occupancy_need(definitions, suggestions, room_id))
        staged.append({"reaction_id": edit["object_id"], "needs": needs})
    return goals, staged
