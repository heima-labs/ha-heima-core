"""Layer-8 object queries over the currently installed composition."""

import json
from collections.abc import Mapping
from dataclasses import asdict
from importlib import import_module
from typing import Protocol, TypedDict, cast

from ...runtime.actuator_staging import ActuatorDefaults
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.change_set_staging import decode_change_set
from ...runtime.configuration_suggestions import (
    SuggestionGeneration,
    SuggestionKey,
    SuggestionSource,
    compute_configuration_suggestions,
    template_prefill,
)
from ...runtime.form_schema import SchemaReferences, form_schema, plain
from ...runtime.fusion_staging import FactRef, FormulaStrategy
from ...runtime.goal_device_needs import derive_goal_device_needs
from ...runtime.ha_inventory_snapshot import DerivationExclusion, ReconciliationHold
from ...runtime.layer2_definition_json import encode_layer2_definition
from ...runtime.layer2_record import layer2_objects, read_layer2_record
from ...runtime.layer5_definition_json import encode_layer5_definition
from ...runtime.layer6_recipient_staging import decode_recipient, read_layer6_frame
from ...runtime.object_definition_fingerprint import object_definition_fingerprint
from ...runtime.reaction_descriptors import REGISTERED_REACTION_DESCRIPTORS
from ...runtime.reconciliation_hold_entry import reconciliation_hold_entry
from ...runtime.registry_producer_signatures import registry_producer_signatures
from ...runtime.room_staging import room_derivation_key
from ...runtime.staging_error import StagingFailure, StaleChangeSetBase
from ...runtime.successor_change_set import decode_successor_change_set
from ...storage.read_composed_generation import StoredLayerDefinition
from .change_set_snapshot import _HassWithServices, snapshot_notify_services
from .startup import HAStartupRuntime
from .suggestion_dismissal_store import SuggestionDismissalStore
from .suggestion_snapshot import snapshot_suggestion_ha

_OBJECT_KINDS = frozenset(
    {
        "room",
        "opening",
        "zone",
        "zone_role_binding",
        "person",
        "declared_context_source",
        "guest_stay_defaults",
        "actuator_defaults",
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
        "derivation_exclusion",
        "reconciliation_hold",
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


def _suggestion_key(value: object) -> SuggestionKey | None:
    if not isinstance(value, Mapping) or set(value) != {"source", "source_id"}:
        return None
    source = value["source"]
    source_id = value["source_id"]
    sources = {
        "ha_area",
        "ha_label",
        "floor",
        "person_user",
        "actuator_entity",
        "discovery_entity",
        "device_sibling",
    }
    if not isinstance(source, str) or source not in sources:
        return None
    if not isinstance(source_id, str) or not source_id:
        return None
    return SuggestionKey(cast(SuggestionSource, source), source_id)


def _objects(active: ChangeSetPreview, kind: str) -> list[dict[str, object]]:
    if kind == "recipient":
        return [
            {
                "object_kind": kind,
                "object_id": item.object_id,
                "definition": item.definition,
                "fingerprint": object_definition_fingerprint(
                    kind, decode_recipient(item.definition, item.object_id)
                ),
                "editable_fields": None,
            }
            for item in read_layer6_frame(active.records[4]).objects
        ]
    if kind in ("reaction", "guard_profile"):
        archive = json.loads(active.records[3].definition_bytes)
        key = "definitions" if kind == "reaction" else "guard_profiles"
        id_key = "reaction_id" if kind == "reaction" else "guard_profile_id"
        used_by: dict[str, list[str]] = {}
        if kind == "guard_profile":
            for reaction in archive.get("definitions", ()):
                guard_profile_id = reaction["configuration"].get("guard_profile_id")
                if guard_profile_id is not None:
                    used_by.setdefault(guard_profile_id, []).append(reaction["reaction_id"])
            for reaction_ids in used_by.values():
                reaction_ids.sort()
        return [
            {
                "object_kind": kind,
                "object_id": item[id_key],
                "definition": encode_layer5_definition(kind, item),
                "fingerprint": object_definition_fingerprint(kind, item),
                "editable_fields": None,
                **({"used_by": used_by.get(item[id_key], [])} if kind == "guard_profile" else {}),
            }
            for item in archive.get(key, ())
        ]
    if kind not in {
        "room",
        "zone",
        "opening",
        "sensor",
        "fusion_rule",
        "person",
        "actuator",
        "actuator_defaults",
        "derivation_exclusion",
        "reconciliation_hold",
    }:
        return []
    layer2 = read_layer2_record(cast(StoredLayerDefinition, active.records[0]))
    stored = {
        item.object_id: item.definition for item in layer2.frame.objects if item.object_kind == kind
    }
    stored_values = dict(zip(stored, layer2_objects(layer2, kind)))
    if kind in ("derivation_exclusion", "reconciliation_hold"):
        values = tuple(stored_values.values())
        if kind == "derivation_exclusion":
            return [
                {
                    "object_kind": kind,
                    "object_id": f"{item.key.source}:{item.key.source_id}",
                    "definition": stored[f"{item.key.source}:{item.key.source_id}"],
                    "fingerprint": object_definition_fingerprint(kind, item),
                    "editable_fields": [],
                }
                for item in cast(tuple[DerivationExclusion, ...], values)
            ]
        return [
            {
                **reconciliation_hold_entry(item),
                "definition": stored[f"{item.object_kind}:{item.object_id}"],
            }
            for item in cast(tuple[ReconciliationHold, ...], values)
        ]
    registry = active.registry
    definitions: Mapping[str, object]
    if kind == "room":
        definitions = registry.rooms.by_id
    elif kind == "zone":
        definitions = registry.zones.by_id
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
    elif kind == "actuator_defaults":
        defaults = registry.actuator_defaults
        return [
            {
                "object_kind": kind,
                "object_id": kind,
                "definition": stored.get(kind, encode_layer2_definition(kind, ActuatorDefaults())),
                "fingerprint": None
                if defaults is None
                else object_definition_fingerprint(kind, stored_values[kind]),
                "authored": defaults is not None,
                "editable_fields": None,
            }
        ]
    else:
        return []
    actuator_used_by: dict[str, list[str]] = {}
    if kind == "actuator":
        archive = json.loads(active.records[3].definition_bytes)
        references: dict[str, set[str]] = {}
        for reaction in archive.get("definitions", ()):
            for member in reaction["configuration"].get("bundle", ()):
                references.setdefault(member["actuator_id"], set()).add(reaction["reaction_id"])
        actuator_used_by = {
            actuator_id: sorted(reactions) for actuator_id, reactions in references.items()
        }
    return [
        {
            "object_kind": kind,
            "object_id": object_id,
            "definition": stored.get(object_id, encode_layer2_definition(kind, definition)),
            "fingerprint": object_definition_fingerprint(
                kind, stored_values.get(object_id, definition)
            ),
            "editable_fields": (
                ["/display_name", "/enclosure", "/floor"]
                if kind == "room"
                else ["/stability"]
                if object_id in registry.generated_ids
                else None
            ),
            **({"used_by": actuator_used_by.get(object_id, [])} if kind == "actuator" else {}),
        }
        for object_id, definition in sorted(definitions.items())
    ]


def register_object_websocket(hass: object, runtime: HAStartupRuntime) -> None:
    """Expose only staged active objects, never raw stored bytes."""
    websocket_api = import_module("homeassistant.components.websocket_api")
    storage = import_module("homeassistant.helpers.storage")
    voluptuous = import_module("voluptuous")
    dismissals = SuggestionDismissalStore(storage.Store(hass, 1, "heima_v3_suggestion_dismissals"))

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
        item = (
            None
            if active is None
            else next(
                (
                    candidate
                    for candidate in _objects(active, message["object_kind"])
                    if candidate["object_id"] == message["object_id"]
                ),
                None,
            )
        )
        if active is not None and item is not None and message["object_kind"] == "room":
            room = active.registry.rooms.by_id[message["object_id"]]
            key = room_derivation_key(room)
            item = {
                **item,
                "derivation_key": {"source": key.source, "source_id": key.source_id},
            }
        connection.send_result(
            message["id"],
            {
                "composed_generation_id": (
                    None if active is None else active.producers.manifest.composed_generation_id
                ),
                "object": item,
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

    async def list_suggestions(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        active = runtime.active_composition
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                cast(int, message["id"]),
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        registry = None if active is None else active.registry
        generation = (
            SuggestionGeneration()
            if registry is None
            else SuggestionGeneration(
                registry.rooms.rooms,
                registry.zones.zones,
                registry.persons.persons,
                registry.sensors.sensors,
                registry.actuators.actuators,
                registry.actuator_defaults,
            )
        )
        if "change_set" in message:
            try:
                decoded = (
                    decode_change_set(message["change_set"])
                    if active is None
                    else decode_successor_change_set(
                        message["change_set"],
                        active,
                        consent_authority_person_ids=await runtime.consent_authority_person_ids(),
                    )
                )
            except StaleChangeSetBase as stale:
                connection.send_error(cast(int, message["id"]), "conflict", str(stale))
                return
            except StagingFailure as failure:
                connection.send_error(cast(int, message["id"]), failure.code, str(failure))
                return
            definitions = decoded.definitions
            generation = SuggestionGeneration(
                definitions.rooms,
                definitions.zones,
                definitions.persons,
                definitions.sensors,
                definitions.actuators,
                definitions.actuator_defaults,
            )
        suggestions = compute_configuration_suggestions(generation, snapshot_suggestion_ha(_hass))
        room_keys = frozenset(
            SuggestionKey(cast(SuggestionSource, key.source), key.source_id)
            for room in generation.rooms
            for key in (room_derivation_key(room),)
        )
        valid_keys = frozenset(item.key for item in suggestions) | room_keys
        dismissed = await dismissals.retain(valid_keys)
        show_dismissed = message.get("show_dismissed", False) is True
        visible = [
            {**suggestion.as_dict(), "dismissed": suggestion.key in dismissed}
            for suggestion in suggestions
            if show_dismissed or suggestion.key not in dismissed
        ]
        connection.send_result(
            cast(int, message["id"]),
            {
                "composed_generation_id": (
                    None if active is None else active.producers.manifest.composed_generation_id
                ),
                "suggestions": visible,
            },
        )

    async def list_goals(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        active = runtime.active_composition
        message_id = cast(int, message["id"])
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                message_id, "not_ready", "Committed configuration has not been restaged"
            )
            return
        try:
            change_set = message.get("change_set")
            use_active = "change_set" not in message
            if active is not None:
                if isinstance(change_set, dict):
                    if change_set.keys() == {"base_composed_generation_id", "edits"}:
                        if change_set["edits"] == []:
                            if (
                                change_set["base_composed_generation_id"]
                                != active.producers.manifest.composed_generation_id
                            ):
                                raise StaleChangeSetBase()
                            use_active = True
            if not use_active:
                decoded = (
                    decode_change_set(change_set)
                    if active is None
                    else decode_successor_change_set(
                        change_set,
                        active,
                        consent_authority_person_ids=await runtime.consent_authority_person_ids(),
                    )
                )
                definitions = decoded.definitions
                generation = SuggestionGeneration(
                    definitions.rooms,
                    definitions.zones,
                    definitions.persons,
                    definitions.sensors,
                    definitions.actuators,
                    definitions.actuator_defaults,
                    definitions.fusions,
                )
                layer5_edits = decoded.layer5_edits
            else:
                registry = None if active is None else active.registry
                generation = (
                    SuggestionGeneration()
                    if registry is None
                    else SuggestionGeneration(
                        registry.rooms.rooms,
                        registry.zones.zones,
                        registry.persons.persons,
                        registry.sensors.sensors,
                        registry.actuators.actuators,
                        registry.actuator_defaults,
                        registry.fusions.rules,
                    )
                )
                layer5_edits = ()
        except StaleChangeSetBase as stale:
            connection.send_error(message_id, "conflict", str(stale))
            return
        except StagingFailure as failure:
            if failure.owner_layer is None:
                connection.send_error(
                    message_id, "invalid_format", "Candidate has no edit reference"
                )
            else:
                connection.send_result(message_id, {"errors": [failure.as_error().as_dict()]})
            return
        snapshot = snapshot_suggestion_ha(_hass)
        suggestions = compute_configuration_suggestions(generation, snapshot)
        profiles = (
            []
            if active is None
            else [
                cast(dict[str, object], item["definition"])
                for item in _objects(active, "guard_profile")
            ]
        )
        reaction_ids = (
            set()
            if active is None
            else {cast(str, item["object_id"]) for item in _objects(active, "reaction")}
        )
        for edit in layer5_edits:
            if edit["object_kind"] == "reaction":
                if edit["operation"] == "add":
                    reaction_ids.add(cast(str, edit["object_id"]))
            if edit["object_kind"] == "guard_profile":
                profiles = [
                    profile
                    for profile in profiles
                    if profile["guard_profile_id"] != edit["object_id"]
                ]
                if edit["operation"] in ("add", "replace"):
                    profiles.append(cast(dict[str, object], edit["payload"]))
        goals, staged = derive_goal_device_needs(
            generation,
            layer5_edits,
            suggestions,
            snapshot,
            cast(str, message["room_id"]),
            reaction_ids=reaction_ids,
            guard_profiles=tuple(profiles),
        )
        connection.send_result(
            message_id,
            {
                "composed_generation_id": (
                    None if active is None else active.producers.manifest.composed_generation_id
                ),
                "room_id": message["room_id"],
                "goals": goals,
                "staged_reactions": staged,
                "errors": [],
            },
        )

    def get_form_schema(_hass: object, connection: _Connection, message: _ListMessage) -> None:
        kind = message["object_kind"]
        if kind not in {
            "room",
            "opening",
            "zone",
            "zone_role_binding",
            "person",
            "sensor",
            "fusion_rule",
            "actuator",
            "guard_profile",
            "declared_context_source",
            "guest_stay_defaults",
            "actuator_defaults",
            "recipient",
        }:
            connection.send_error(message["id"], "invalid_format", "Unknown form kind")
            return
        active = runtime.active_composition
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                message["id"],
                "not_ready",
                "Committed configuration has not been restaged",
            )
            return
        services = (
            tuple(
                sorted(
                    "notify." + name
                    for name in snapshot_notify_services(cast(_HassWithServices, _hass))
                )
            )
            if kind == "recipient"
            else ()
        )
        refs = SchemaReferences(notify_services=services)
        if active is not None:
            registry = active.registry
            refs = SchemaReferences(
                tuple(sorted(registry.rooms.by_id)),
                tuple(sorted(registry.zones.by_id)),
                tuple(sorted(registry.topology.by_opening_id)),
                tuple(
                    sorted(
                        {
                            *(sensor.fact_type for sensor in registry.sensors.sensors),
                            *(rule.produces for rule in registry.fusions.rules),
                        }
                    )
                ),
                tuple(
                    FactRef(claim.fact_type, claim.where)
                    for claim in registry.producers.state_claims
                ),
                fusion_producers=tuple(
                    (
                        rule,
                        registry.fusions.value_contracts[(rule.produces, rule.where)],
                    )
                    for rule in registry.fusions.rules
                    if isinstance(rule.strategy, FormulaStrategy)
                ),
                notify_services=services,
                state_producers=tuple(
                    (FactRef(fact_type, where), signature.value_contract)
                    for (fact_type, where), signature in registry_producer_signatures(
                        registry
                    ).items()
                )
                if kind == "guard_profile"
                else (),
                sensor_producers=registry.sensors.sensors if kind == "guard_profile" else (),
            )
        connection.send_result(message["id"], plain(asdict(form_schema(kind, refs))))

    def get_template_prefill(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        message_id = cast(int, message["id"])
        template_id = cast(str, message["template_id"])
        entity_id = cast(str, message["entity_id"])
        templates = (
            *form_schema("sensor").templates,
            *form_schema("actuator").templates,
        )
        if not any(item.template_id == template_id for item in templates):
            connection.send_error(message_id, "invalid_format", "Unknown template id")
            return
        active = runtime.active_composition
        if runtime.stored_composition is not None and active is None:
            connection.send_error(
                message_id, "not_ready", "Committed configuration has not been restaged"
            )
            return
        registry = None if active is None else active.registry
        generation = (
            SuggestionGeneration()
            if registry is None
            else SuggestionGeneration(
                registry.rooms.rooms,
                registry.zones.zones,
                registry.persons.persons,
                registry.sensors.sensors,
                registry.actuators.actuators,
                registry.actuator_defaults,
            )
        )
        snapshot = snapshot_suggestion_ha(_hass)
        entity = next((item for item in snapshot.entities if item.entity_id == entity_id), None)
        if entity is None:
            connection.send_error(
                message_id,
                "template_not_applicable",
                "template_not_applicable.entity_missing",
            )
            return
        suggestion = template_prefill(template_id, entity, generation, snapshot)
        if suggestion is None:
            connection.send_error(
                message_id,
                "template_not_applicable",
                "template_not_applicable.rule_mismatch",
            )
            return
        result = suggestion.as_dict()
        for field in ("key", "operation", "expected_fingerprint"):
            del result[field]
        connection.send_result(message_id, result)

    async def set_dismissal(
        connection: _Connection,
        message: dict[str, object],
        *,
        restore: bool,
    ) -> None:
        message_id = cast(int, message["id"])
        operation_id = message.get("operation_id")
        key = _suggestion_key(message.get("key"))
        if not isinstance(operation_id, str) or not operation_id or key is None:
            connection.send_error(message_id, "invalid_format", "Invalid suggestion command")
            return
        if restore:
            await dismissals.restore(key)
        else:
            await dismissals.dismiss(key)
        connection.send_result(
            message_id,
            {
                "operation_id": operation_id,
                "key": {"source": key.source, "source_id": key.source_id},
                "dismissed": not restore,
            },
        )

    async def dismiss_suggestion(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        await set_dismissal(connection, message, restore=False)

    async def restore_suggestion(
        _hass: object, connection: _Connection, message: dict[str, object]
    ) -> None:
        await set_dismissal(connection, message, restore=True)

    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/objects/list", voluptuous.Required("object_kind"): str}
        )(websocket_api.require_admin(list_objects)),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/objects/get",
                voluptuous.Required("object_kind"): str,
                voluptuous.Required("object_id"): str,
            }
        )(websocket_api.require_admin(get_object)),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command({"type": "heima/v3/reactions/descriptors"})(
            websocket_api.require_admin(reaction_descriptors)
        ),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {"type": "heima/v3/forms/schema", voluptuous.Required("object_kind"): str}
        )(websocket_api.require_admin(get_form_schema)),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/forms/template_prefill",
                voluptuous.Required("template_id"): str,
                voluptuous.Required("entity_id"): str,
            }
        )(websocket_api.require_admin(get_template_prefill)),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/suggestions/list",
                voluptuous.Optional("show_dismissed", default=False): bool,
                voluptuous.Optional("change_set"): dict,
            }
        )(websocket_api.require_admin(websocket_api.async_response(list_suggestions))),
    )
    websocket_api.async_register_command(
        hass,
        websocket_api.websocket_command(
            {
                "type": "heima/v3/goals/list",
                voluptuous.Required("room_id"): str,
                voluptuous.Optional("change_set"): dict,
            }
        )(websocket_api.require_admin(websocket_api.async_response(list_goals))),
    )
    for command, handler in (
        ("dismiss", dismiss_suggestion),
        ("restore", restore_suggestion),
    ):
        websocket_api.async_register_command(
            hass,
            websocket_api.websocket_command(
                {
                    "type": f"heima/v3/suggestions/{command}",
                    voluptuous.Required("operation_id"): str,
                    voluptuous.Required("key"): dict,
                }
            )(websocket_api.require_admin(websocket_api.async_response(handler))),
        )
