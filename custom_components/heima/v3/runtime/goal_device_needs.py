"""Derive Room goal device needs from registered contracts and a HA snapshot."""

from typing import cast

from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from .configuration_suggestions import ConfigurationSuggestion, SuggestionGeneration
from .light_state_translation import core_translation_pairs
from .reaction_descriptors import REGISTERED_REACTION_DESCRIPTORS
from .reaction_guard_capabilities import (
    public_default_guard_binding,
    routine_required_capabilities,
)
from .suggestion_snapshot import SuggestionHASnapshot

_OCCUPANCY_TEMPLATE = "layer2.occupancy_evidence"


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
        goals.append(
            {
                "reaction_descriptor_id": descriptor.reaction_descriptor_id,
                "version": descriptor.version,
                "label_key": descriptor.label_key,
                "needs": needs,
                "required_guard_bindings": [
                    binding
                    for capability in routine_required_capabilities(descriptor.legal_action_intents)
                    if (binding := public_default_guard_binding(capability)) is not None
                ],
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
