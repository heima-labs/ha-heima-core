"""Stage the first direct routine bundle against one composed candidate."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.generations import LayerGenerationRef
from ..contracts.location import Location
from ..contracts.timing import LearnedWindow, Window
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord, stage_layer_record
from .layer5_definition_json import decode_layer5_definition, encode_layer5_definition
from .light_state_translation import (
    compiled_light_variant,
    light_delay_permission,
    translate_light_state,
)
from .reaction_descriptor_labels import SHIPPED_REACTION_LOCALES
from .reaction_descriptors import ROUTINE_ACTUATION_BUNDLE
from .reaction_guard_capabilities import (
    OCCUPANCY_BINDING,
    ROUTINE_PERMITTED_CAPABILITIES,
    public_default_guard_binding,
    routine_required_capabilities,
    validate_ambient_dark_binding,
    validate_opening_security_binding,
    validate_quiet_hours_binding,
    validate_weather_binding,
)
from .reaction_presentation import reaction_composed_collision_key
from .registry_candidate import RegistryCandidate
from .room_staging import presentation_name_key
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .staging_error import StagingFailure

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


def _record(
    value: object, fields: frozenset[str], label: str, path: str | None = None
) -> dict[str, object]:
    if type(value) is not dict:
        raise StagingFailure("invalid_type", path or None, f"{label} needs an object")
    missing = fields - value.keys()
    if missing:
        field_path = (
            f"{path}/{next(iter(missing))}"
            if len(missing) == 1 and path is not None
            else path or None
        )
        raise StagingFailure("required", field_path, f"{label} needs its complete field set")
    if value.keys() != fields:
        raise StagingFailure("invalid_value", path or None, f"{label} has unexpected fields")
    return cast(dict[str, object], value)


def _room(value: object, label: str, path: str | None = None) -> Location:
    row = _record(value, frozenset({"scope", "room_id"}), label, path)
    if type(row["scope"]) is not str:
        raise StagingFailure(
            "invalid_type",
            f"{path}/scope" if path else None,
            f"{label} scope needs a string",
        )
    if row["scope"] != "room":
        raise StagingFailure(
            "invalid_value",
            f"{path}/scope" if path else None,
            f"{label} must name one Room",
        )
    if type(row["room_id"]) is not str:
        raise StagingFailure(
            "invalid_type",
            f"{path}/room_id" if path else None,
            f"{label} must name one Room",
        )
    try:
        return Location("room", room_id=row["room_id"])
    except (TypeError, ValueError) as error:
        raise StagingFailure(
            "invalid_value",
            f"{path}/room_id" if path else None,
            f"{label} must name one Room",
        ) from error


def _window(value: object, path: str) -> Window:
    try:
        return Window(cast(float, value))
    except TypeError as error:
        raise StagingFailure("invalid_type", path, "Delay needs a number") from error
    except ValueError as error:
        raise StagingFailure(
            "out_of_range", path, "Delay needs a positive finite value", {"min": 0}
        ) from error


def _validate_direct_envelope(
    value: object, subject: Location, registry: RegistryCandidate
) -> None:
    path = "/canonical_envelope"
    if type(value) is dict:
        if value.keys() != {"axes", "supported_cells"}:
            raise StagingFailure("invalid_value", path, "Envelope needs axes and cells")
    row = _record(value, frozenset({"axes", "supported_cells"}), "Envelope", path)
    axes = row["axes"]
    cells = row["supported_cells"]
    if type(axes) is not list or type(cells) is not list:
        raise StagingFailure("invalid_type", path, "Envelope axes and cells need arrays")
    if not axes:
        if row != ROUTINE_ACTUATION_BUNDLE.permitted_direct_envelope:
            raise StagingFailure("invalid_value", path, "Routine needs the direct envelope")
        return
    permitted = ROUTINE_ACTUATION_BUNDLE.optional_direct_axes
    if axes != [axis for axis in permitted if axis in axes]:
        raise StagingFailure("invalid_value", f"{path}/axes", "Optional axes need canonical order")
    if len(cells) != 1:
        raise StagingFailure(
            "invalid_value", f"{path}/supported_cells", "Select one bucket per axis"
        )
    item = _record(
        cells[0],
        frozenset({"axis_values", "support", "calibrated"}),
        "Envelope cell",
        f"{path}/supported_cells/0",
    )
    values = item["axis_values"]
    if (
        type(values) is not list
        or len(values) != len(axes)
        or item["support"] is not None
        or item["calibrated"] is not None
    ):
        raise StagingFailure("invalid_value", f"{path}/supported_cells/0", "Invalid direct cell")
    for bucket in values:
        if (
            type(bucket) is not dict
            or bucket.keys() != {"kind", "value"}
            or bucket["kind"] != "boolean"
            or type(bucket["value"]) is not bool
        ):
            raise StagingFailure(
                "invalid_value", f"{path}/supported_cells/0/axis_values", "Boolean bucket required"
            )
    for axis in axes:
        fact_type = "quiet_hours.active" if axis["slot_id"] == "quiet_hours" else "privacy.active"
        where = Location("casa") if axis["slot_id"] == "quiet_hours" else subject
        contract = registry.sensors.value_contracts.get((fact_type, where))
        if contract is None:
            if axis["slot_id"] == "quiet_hours":
                contract = registry.fusions.value_contracts.get((fact_type, where))
        if contract is None:
            raise StagingFailure(
                "unknown_reference",
                path,
                "Optional axis needs a staged Layer-2 producer",
                {"reference_kind": "state_producer"},
            )
        if contract != FactValueContract("boolean"):
            raise StagingFailure("invalid_value", path, "Optional axis needs a boolean producer")


def _guard_bindings(bindings: object, subject: Location, registry: RegistryCandidate) -> None:
    """Validate one canonical binding per permitted capability."""
    if type(bindings) is not list:
        raise StagingFailure("invalid_type", "/bindings", "Guard bindings need an array")
    ids = [item.get("capability_id") if type(item) is dict else None for item in bindings]
    if any(item not in ROUTINE_PERMITTED_CAPABILITIES for item in ids):
        index = next(i for i, item in enumerate(ids) if item not in ROUTINE_PERMITTED_CAPABILITIES)
        raise StagingFailure(
            "invalid_value",
            f"/bindings/{index}/capability_id",
            "Routine guard contract does not permit this capability",
        )
    if ids != sorted(set(cast(list[str], ids))):
        raise StagingFailure(
            "duplicate",
            "/bindings",
            "Guard bindings need one canonical entry per capability",
        )
    if "occupancy" in ids and bindings[ids.index("occupancy")] != OCCUPANCY_BINDING:
        raise StagingFailure(
            "invalid_value",
            "/bindings",
            "Routine guard profile needs the exact casa occupancy binding",
        )
    if "ambient_dark" in ids:
        validate_ambient_dark_binding(
            cast(dict[str, object], bindings[0]), "/bindings/0", subject, registry
        )
    if "quiet_hours.v1" in ids:
        index = ids.index("quiet_hours.v1")
        validate_quiet_hours_binding(
            cast(dict[str, object], bindings[index]), f"/bindings/{index}", registry
        )
    if "opening_security" in ids:
        index = ids.index("opening_security")
        validate_opening_security_binding(
            cast(dict[str, object], bindings[index]),
            f"/bindings/{index}/canonical_binding",
            registry,
        )
    for capability_id in ("precipitation", "wind"):
        if capability_id in ids:
            index = ids.index(capability_id)
            validate_weather_binding(
                cast(dict[str, object], bindings[index]),
                f"/bindings/{index}",
                capability_id,
                registry,
            )


def _definition_failure(kind: str, failure: StagingFailure) -> StagingFailure:
    """Address public fields after the archive-input validation has run."""
    path = failure.field_path
    if path is None:
        return failure
    if kind == "reaction" and path.split("/")[1] in _REACTION_FIELDS - {
        "reaction_descriptor_id",
        "reaction_descriptor_version",
        "subject",
    } | {"minimum_delay_seconds", "seed_delay_seconds"}:
        path = "/canonical_descriptor_configuration" + path
    elif kind == "guard_profile" and path.startswith("/bindings/"):
        parts = path.split("/")
        if len(parts) > 3:
            if parts[3] in (
                "capability_id",
                "version",
                "fact_type",
                "where",
                "kind",
                "unit",
                "limit",
                "occupancy",
                "alarm_mode",
            ):
                parts.insert(
                    3,
                    "capability"
                    if parts[3] in ("capability_id", "version")
                    else "canonical_binding",
                )
                path = "/".join(parts)
    return StagingFailure(failure.code, path, str(failure), failure.params)


@dataclass(frozen=True, slots=True)
class StagedRoutineReactions:
    record: StagedLayerRecord
    reaction_ids: tuple[str, ...]


def validate_routine_channel_member(
    raw_member: object,
    registry: RegistryCandidate,
    subject: Location,
    *,
    member_path: str,
    timing_path_id: str | None,
    maximum_delay_seconds: float | None,
) -> dict[str, object]:
    """Validate and compile one channel binding for staging and impact checks."""
    member = _record(raw_member, _MEMBER_FIELDS, "Routine member", member_path)
    actuator_id = member["actuator_id"]
    if type(actuator_id) is not str:
        raise StagingFailure(
            "invalid_type",
            f"{member_path}/actuator_id",
            "Routine member Actuator id needs a string",
        )
    if actuator_id not in registry.actuators.by_id:
        raise StagingFailure(
            "unknown_reference",
            f"{member_path}/actuator_id",
            "Routine member needs a staged Actuator",
            {"reference_kind": "actuator"},
        )
    actuator = registry.actuators.by_id[actuator_id]
    if actuator.where != subject or actuator.hold_duration is None:
        raise StagingFailure(
            "invalid_value",
            f"{member_path}/actuator_id",
            "Routine Actuator needs the same Room and a hold duration",
        )
    channel_id = member["controlled_channel"]
    if type(channel_id) is not str:
        raise StagingFailure(
            "invalid_type",
            f"{member_path}/controlled_channel",
            "Routine member channel id needs a string",
        )
    channel = next(
        (item for item in actuator.channels if item.controlled_channel == channel_id),
        None,
    )
    if channel is None:
        raise StagingFailure(
            "unknown_reference",
            f"{member_path}/controlled_channel",
            "Routine member needs a staged channel",
            {"reference_kind": "channel"},
        )
    parameters = _record(
        member["parameters"],
        frozenset({"power"}),
        "Light target",
        f"{member_path}/parameters",
    )
    if type(parameters["power"]) is not bool:
        raise StagingFailure(
            "invalid_type",
            f"{member_path}/parameters/power",
            "Light-state target power must be boolean",
        )
    try:
        translated = translate_light_state(
            cast(str, member["action_intent"]),
            channel.channel_kind,
            channel.actuation_adapter_id,
            parameters["power"],
        )
    except StagingFailure as failure:
        raise failure.prefix(member_path) from failure
    permission = (
        None
        if timing_path_id is None
        else light_delay_permission(
            translated,
            timing_path_id=timing_path_id,
            maximum_seconds=cast(float, maximum_delay_seconds),
        )
    )
    return {
        "member": member,
        "target_contract_id": translated.target_contract_id,
        "target": translated.values,
        "targeted_facets": translated.targeted_facets,
        "expected_channel_state": translated.expected_channel_state,
        "delay_permission_id": permission,
    }


def validate_routine_catalog_names(
    definitions: list[dict[str, object]],
    registry: RegistryCandidate,
    labels: Mapping[str, Mapping[str, str]],
) -> None:
    """Check catalog names across active and newly compiled definitions."""
    explicit_names: dict[str, str] = {}
    composed_names: set[tuple[str, object]] = set()
    stable_rendered_names: set[str] = set()
    for definition in definitions:
        config = cast(dict[str, object], definition["configuration"])
        subject = _room(config["subject"], "Reaction subject")
        name = cast(str | None, definition["display_name"])
        if name is not None:
            key = presentation_name_key(name, explicit=False)
            if key in explicit_names:
                raise StagingFailure("duplicate", "/display_name", "Duplicate Reaction name").bind(
                    "layer5", "reaction", cast(str, definition["reaction_id"])
                )
            explicit_names[key] = cast(str, definition["reaction_id"])
        else:
            room = registry.rooms.by_id.get(cast(str, subject.room_id))
            for locale in SHIPPED_REACTION_LOCALES:
                composed_key = reaction_composed_collision_key(
                    cast(str, config["reaction_descriptor_id"]),
                    subject,
                    locale=locale,
                    labels=labels,
                )
                if composed_key in composed_names:
                    raise StagingFailure(
                        "duplicate", "/display_name", "Duplicate Reaction name"
                    ).bind("layer5", "reaction", cast(str, definition["reaction_id"]))
                composed_names.add(composed_key)
                if room is not None and room.display_name is not None:
                    label = labels[locale][cast(str, config["reaction_descriptor_id"])]
                    stable_rendered_names.add(
                        presentation_name_key(f"{label} · {room.display_name}", explicit=False)
                    )
    collisions = explicit_names.keys() & stable_rendered_names
    if collisions:
        collision = next(iter(collisions))
        raise StagingFailure("duplicate", "/display_name", "Duplicate Reaction name").bind(
            "layer5", "reaction", explicit_names[collision]
        )


def stage_routine_reactions(
    edits: tuple[dict[str, object], ...],
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    labels: Mapping[str, Mapping[str, str]],
    capability_results: dict[str, dict[str, object]] | None = None,
) -> StagedRoutineReactions:
    """Validate first-install Layer-5 edits and archive their compiled plans."""
    if not edits:
        from ..storage.empty_layer_generation import stage_empty_layer_generation

        return StagedRoutineReactions(stage_empty_layer_generation("layer5"), ())
    profiles: dict[str, tuple[Location, dict[str, object]]] = {}
    reactions: list[dict[str, object]] = []
    reaction_public_fields: dict[str, tuple[object, object]] = {}
    claims = {(claim.fact_type, claim.where.key) for claim in semantic.state_claims}
    for edit in edits:
        kind = edit["object_kind"]
        object_id = cast(str, edit["object_id"])
        try:
            if kind in ("guard_profile", "reaction"):
                raw_payload = edit["payload"]
                edit = {
                    **edit,
                    "payload": decode_layer5_definition(
                        kind,
                        raw_payload,
                        object_id,
                        defer_reaction_validation=kind == "reaction",
                    ),
                }
                if kind == "reaction":
                    public_reaction = cast(dict[str, object], raw_payload)
                    reaction_public_fields[object_id] = (
                        public_reaction["reaction_id"],
                        public_reaction["relation_profile"],
                    )
            if kind == "guard_profile":
                row = _record(edit["payload"], _PROFILE_FIELDS, "Guard profile", "")
                subject = _room(row["subject"], "Guard profile subject", "/subject")
                if subject.room_id not in registry.rooms.by_id:
                    raise StagingFailure(
                        "unknown_reference",
                        "/subject/room_id",
                        "Guard profile Room is not staged",
                        {"reference_kind": "room"},
                    )
                _guard_bindings(row["bindings"], subject, registry)
                if (
                    any(
                        binding["capability_id"] == "occupancy"
                        for binding in cast(list[dict[str, object]], row["bindings"])
                    )
                    and ("occupancy", ("casa",)) not in claims
                ):
                    raise StagingFailure(
                        "unknown_reference",
                        "/bindings",
                        "Routine occupancy guard needs a staged casa occupancy claim",
                        {"reference_kind": "occupancy_claim"},
                    )
                profiles[object_id] = (subject, row)
            elif kind == "reaction":
                reactions.append(edit)
        except StagingFailure as failure:
            raise _definition_failure(cast(str, kind), failure).bind(
                "layer5", cast(str, kind), object_id
            ) from failure
    definitions: list[dict[str, object]] = []
    for edit in reactions:
        reaction_id = cast(str, edit["object_id"])
        try:
            payload = edit["payload"]
            if type(payload) is not dict:
                raise StagingFailure("invalid_type", None, "Reaction payload needs an object")
            display_name = payload.get("display_name")
            group_label = payload.get("group_label")
            configuration = {
                key: value
                for key, value in payload.items()
                if key not in ("display_name", "group_label")
            }
            row = _record(
                configuration,
                _DELAYED_REACTION_FIELDS
                if isinstance(payload, dict) and payload.get("timing_path_id") is not None
                else _REACTION_FIELDS,
                "Direct routine Reaction",
                "",
            )
            if (row["reaction_descriptor_id"], row["reaction_descriptor_version"]) != (
                ROUTINE_ACTUATION_BUNDLE.reaction_descriptor_id,
                ROUTINE_ACTUATION_BUNDLE.version,
            ):
                raise StagingFailure("unsupported", None, "Unsupported direct Reaction descriptor")
            subject = _room(row["subject"], "Reaction subject", "/subject")
            if subject.room_id not in registry.rooms.by_id:
                raise StagingFailure(
                    "unknown_reference",
                    "/subject/room_id",
                    "Reaction Room is not staged",
                    {"reference_kind": "room"},
                )
            trigger: dict[str, object] | None = None
            trigger_failure: StagingFailure | None = None
            try:
                trigger = _record(row["trigger"], _TRIGGER_FIELDS, "Routine trigger", "/trigger")
                trigger_where = _room(
                    trigger["where"], "Routine trigger Location", "/trigger/where"
                )
                if trigger["kind"] != "state_transition":
                    raise StagingFailure(
                        "invalid_value",
                        "/trigger/kind",
                        "Routine needs a state transition",
                    )
                if trigger["fact_type"] != "occupancy":
                    raise StagingFailure(
                        "invalid_value", "/trigger/fact_type", "Routine needs occupancy"
                    )
                if trigger_where != subject:
                    raise StagingFailure(
                        "conflict",
                        "/trigger/where",
                        "Routine trigger Room differs from Reaction",
                    )
                if (trigger["from_value"], trigger["to_value"]) not in (
                    ("present", "absent"),
                    ("absent", "present"),
                ):
                    raise StagingFailure(
                        "invalid_value",
                        "/trigger",
                        "Routine needs an occupancy transition",
                    )
                if ("occupancy", subject.key) not in claims:
                    raise StagingFailure(
                        "unknown_reference",
                        "/trigger/where",
                        "Routine needs a staged room occupancy claim",
                        {"reference_kind": "occupancy_claim"},
                    )
            except StagingFailure as failure:
                trigger_failure = failure
            members = row["bundle"]
            if type(members) is not list:
                raise StagingFailure("invalid_type", "/bundle", "Routine bundle needs an array")
            if not 1 <= len(members) <= ROUTINE_ACTUATION_BUNDLE.max_actuation_members:
                raise StagingFailure(
                    "out_of_range",
                    "/bundle",
                    "Routine bundle needs between one and eight members",
                    {"min": 1, "max": 8},
                )
            path = row["timing_path_id"]
            maximum = row["maximum_delay_seconds"]
            if path is None:
                if maximum is not None:
                    raise StagingFailure(
                        "invalid_value",
                        "/maximum_delay_seconds",
                        "Immediate routine cannot declare a delay maximum",
                    )
            elif type(path) is not str:
                raise StagingFailure("invalid_type", "/timing_path_id", "Delay path needs a string")
            elif path not in ROUTINE_ACTUATION_BUNDLE.delay_timer_paths:
                raise StagingFailure(
                    "unsupported", "/timing_path_id", "Invalid room-vacancy delay path"
                )
            elif path in ROUTINE_ACTUATION_BUNDLE.single_member_timing_paths and len(members) != 1:
                raise StagingFailure("invalid_value", "/bundle", "Delayed routine needs one member")
            elif trigger_failure is None:
                valid_trigger = cast(dict[str, object], trigger)
                if (valid_trigger["from_value"], valid_trigger["to_value"]) != (
                    "present",
                    "absent",
                ):
                    raise StagingFailure(
                        "invalid_value",
                        "/trigger",
                        "Delayed routine needs a vacancy trigger",
                    )
            if path is not None:
                if type(maximum) not in (int, float):
                    raise StagingFailure(
                        "invalid_type",
                        "/maximum_delay_seconds",
                        "Room-vacancy maximum needs a number",
                    )
                maximum_window = _window(maximum, "/maximum_delay_seconds")
            compiled: list[dict[str, object]] = []
            for index, raw_member in enumerate(members):
                member_path = f"/bundle/{index}"
                compiled.append(
                    validate_routine_channel_member(
                        raw_member,
                        registry,
                        subject,
                        member_path=member_path,
                        timing_path_id=path,
                        maximum_delay_seconds=cast(float | None, maximum),
                    )
                )
            required = routine_required_capabilities(
                tuple(compiled_light_variant(item) for item in compiled)
            )
            if capability_results is not None:
                capability_results[reaction_id] = {
                    "required_guard_capabilities": [
                        {
                            "capability": {
                                "capability_id": capability_id,
                                "version": "1",
                            },
                            "default_binding": public_default_guard_binding(capability_id),
                        }
                        for capability_id in required
                    ],
                    "permitted_guard_capabilities": [
                        {"capability_id": capability_id, "version": "1"}
                        for capability_id in ROUTINE_PERMITTED_CAPABILITIES
                    ],
                }
            if path is not None:
                minimum = row["minimum_delay_seconds"]
                seed = row["seed_delay_seconds"]
                if type(minimum) not in (int, float):
                    raise StagingFailure(
                        "invalid_type",
                        "/minimum_delay_seconds",
                        "Room-vacancy minimum needs a number",
                    )
                if type(seed) not in (int, float):
                    raise StagingFailure(
                        "invalid_type",
                        "/seed_delay_seconds",
                        "Room-vacancy seed needs a number",
                    )
                try:
                    window = LearnedWindow(
                        _window(seed, "/seed_delay_seconds"),
                        "occupancy",
                        subject,
                        _window(minimum, "/minimum_delay_seconds"),
                        maximum_window,
                    )
                except StagingFailure:
                    raise
                except ValueError as error:
                    raise StagingFailure(
                        "out_of_range",
                        "/seed_delay_seconds",
                        "Room-vacancy seed must be within its bounds",
                    ) from error
                for field, value in (
                    ("minimum_delay_seconds", window.minimum),
                    ("seed_delay_seconds", window.seed),
                    ("maximum_delay_seconds", window.maximum),
                ):
                    if field == "minimum_delay_seconds" and value.seconds < 60:
                        raise StagingFailure(
                            "out_of_range",
                            f"/{field}",
                            "Room-vacancy delay needs 60s minimum",
                            {"min": 60},
                        )
                    if not (value.seconds * 1000).is_integer():
                        raise StagingFailure(
                            "invalid_value",
                            f"/{field}",
                            "Room-vacancy delay needs whole milliseconds",
                        )
            public_id, relation_profile = reaction_public_fields[reaction_id]
            if public_id != reaction_id:
                raise StagingFailure("conflict", "/reaction_id", "Definition id differs from edit")
            if relation_profile is not None:
                raise StagingFailure(
                    "unsupported",
                    "/relation_profile",
                    "Direct routine has no relation profile",
                )
            if display_name is not None:
                if type(display_name) is not str:
                    raise StagingFailure(
                        "invalid_type", "/display_name", "Reaction name needs a string"
                    )
                presentation_name_key(display_name, explicit=True)
            if group_label is not None:
                if type(group_label) is not str:
                    raise StagingFailure(
                        "invalid_type",
                        "/group_label",
                        "Reaction group label needs a string",
                    )
                presentation_name_key(group_label, explicit=True, path="/group_label")
            profile_id = row["guard_profile_id"]
            if type(profile_id) is not str:
                raise StagingFailure(
                    "invalid_type",
                    "/guard_profile_id",
                    "Guard profile id needs a string",
                )
            _validate_direct_envelope(row["canonical_envelope"], subject, registry)
            if trigger_failure is not None:
                raise trigger_failure
            if profile_id not in profiles:
                raise StagingFailure(
                    "unknown_reference",
                    "/guard_profile_id",
                    "Routine Reaction needs a staged guard profile",
                    {"reference_kind": "guard_profile"},
                )
            if profiles[profile_id][0] != subject:
                raise StagingFailure(
                    "conflict",
                    "/guard_profile_id",
                    "Routine guard profile subject differs from Reaction",
                )
            bound = {
                binding["capability_id"]
                for binding in cast(list[dict[str, object]], profiles[profile_id][1]["bindings"])
            }
            if not set(required) <= bound:
                raise StagingFailure(
                    "invalid_value",
                    "/guard_profile_id",
                    "Guard profile lacks a required capability",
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
            definition["display_name"] = display_name
            definition["group_label"] = group_label
            definitions.append(definition)
        except StagingFailure as failure:
            raise _definition_failure("reaction", failure).bind(
                "layer5", "reaction", reaction_id
            ) from failure
    validate_routine_catalog_names(definitions, registry, labels)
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


def _successor_reaction_generation_id(
    definition: dict[str, object], prior_generation_ids: Mapping[str, str]
) -> str:
    """D-I6-6: hash the prior durable configuration generation of the same root."""
    prior = prior_generation_ids[cast(str, definition["reaction_id"])]
    return (
        "reaction-config-"
        + sha256(
            canonical_json_bytes(
                (
                    definition["reaction_id"],
                    prior,
                    definition["configuration"],
                    definition["plan_fingerprint"],
                )
            )
        ).hexdigest()
    )


def restage_routine_reactions(
    stored: StoredLayerDefinition,
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    labels: Mapping[str, Mapping[str, str]],
    additions: tuple[dict[str, object], ...],
    replaced_reaction_ids: frozenset[str],
    removed_reaction_ids: frozenset[str],
    renamed_reaction_ids: frozenset[str],
    readded_reaction_ids: frozenset[str] = frozenset(),
    prior_generation_ids: Mapping[str, str] = MappingProxyType({}),
    capability_results: dict[str, dict[str, object]] | None = None,
) -> StagedRoutineReactions:
    """Recompile stored direct plans under the current frozen core contracts."""
    from ..storage.empty_layer_generation import stage_empty_layer_generation

    empty = stage_empty_layer_generation("layer5")
    if stored.ref == empty.ref and stored.definition_bytes == empty.definition_bytes:
        result = stage_routine_reactions(additions, registry, semantic, labels, capability_results)
        if not readded_reaction_ids:
            return result
        candidate = json.loads(result.record.definition_bytes)
        for definition in candidate["definitions"]:
            if definition["reaction_id"] in readded_reaction_ids:
                definition["configuration_generation_id"] = _successor_reaction_generation_id(
                    definition, prior_generation_ids
                )
        encoded = canonical_json_bytes(candidate)
        fingerprint = sha256(encoded).hexdigest()
        return StagedRoutineReactions(
            stage_layer_record(
                LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint),
                candidate,
            ),
            result.reaction_ids,
        )
    try:
        raw = json.loads(stored.definition_bytes)
        if canonical_json_bytes(raw) != stored.definition_bytes:
            raise StagingFailure("invalid_value", None, "Layer-5 archive is not canonical")
    except (TypeError, ValueError) as error:
        if isinstance(error, StagingFailure):
            raise
        raise StagingFailure("invalid_value", None, "Layer-5 archive is invalid") from error
    root = _record(raw, frozenset({"layer", "definitions", "guard_profiles"}), "Layer-5 archive")
    if (
        root["layer"] != "layer5"
        or type(root["definitions"]) is not list
        or type(root["guard_profiles"]) is not list
    ):
        raise StagingFailure("invalid_value", None, "Layer-5 archive has invalid definitions")
    edits: list[dict[str, object]] = []
    replacements = {
        edit["object_id"]: edit for edit in additions if edit["object_id"] in replaced_reaction_ids
    }
    renames = {
        edit["object_id"]: edit for edit in additions if edit["object_id"] in renamed_reaction_ids
    }
    profile_replacements = {
        edit["object_id"]: edit
        for edit in additions
        if edit.get("object_kind") == "guard_profile" and edit.get("operation") == "replace"
    }
    removed_profile_ids = {
        edit["object_id"]
        for edit in additions
        if edit.get("object_kind") == "guard_profile" and edit.get("operation") == "remove"
    }
    for item in root["guard_profiles"]:
        profile = _record(
            item, frozenset({"guard_profile_id", "definition"}), "Stored guard profile"
        )
        if type(profile["guard_profile_id"]) is not str:
            raise StagingFailure("invalid_type", None, "Stored guard profile id needs a string")
        if profile["guard_profile_id"] in removed_profile_ids:
            continue
        edits.append(
            {
                "object_kind": "guard_profile",
                "object_id": profile["guard_profile_id"],
                "payload": profile_replacements.get(profile["guard_profile_id"], {}).get(
                    "payload", encode_layer5_definition("guard_profile", profile)
                ),
            }
        )
    for item in root["definitions"]:
        fields = frozenset(
            {
                "reaction_id",
                "configuration",
                "compiled_bundle",
                "guard_profile_definition_fingerprint",
                "execution_mode",
                "plan_fingerprint",
            }
        )
        if type(item) is not dict:
            raise StagingFailure("invalid_type", None, "Stored routine Reaction needs an object")
        if not fields <= item.keys():
            raise StagingFailure("required", None, "Stored routine Reaction is missing fields")
        if item.keys() - fields - {"configuration_generation_id", "display_name", "group_label"}:
            raise StagingFailure(
                "invalid_value", None, "Stored routine Reaction has invalid fields"
            )
        definition = cast(dict[str, object], item)
        if "configuration_generation_id" in definition and (
            type(definition["configuration_generation_id"]) is not str
            or not definition["configuration_generation_id"]
        ):
            raise StagingFailure("invalid_value", None, "Stored Reaction generation id is invalid")
        if type(definition["reaction_id"]) is not str:
            raise StagingFailure("invalid_type", None, "Stored routine Reaction id needs a string")
        if definition["reaction_id"] in removed_reaction_ids:
            continue
        rename = renames.get(definition["reaction_id"])
        payload = replacements.get(definition["reaction_id"], {}).get(
            "payload", encode_layer5_definition("reaction", definition)
        )
        metadata = (
            cast(dict[str, object], rename["payload"])
            if rename is not None
            else (
                cast(dict[str, object], payload)
                if definition["reaction_id"] in replacements
                else definition
            )
        )
        payload = {
            **cast(dict[str, object], payload),
            "display_name": metadata.get("display_name"),
            "group_label": metadata.get("group_label"),
        }
        edits.append(
            {
                "object_kind": "reaction",
                "object_id": definition["reaction_id"],
                "payload": payload,
            }
        )
    try:
        result = stage_routine_reactions(
            (*edits, *(edit for edit in additions if edit.get("operation") == "add")),
            registry,
            semantic,
            labels,
            capability_results,
        )
    except StagingFailure as failure:
        if (failure.object_kind, failure.object_id) in {
            (edit["object_kind"], edit["object_id"]) for edit in additions
        }:
            raise
        if failure.object_kind == "reaction" and failure.object_id is not None:
            original = next(
                (item for item in root["definitions"] if item["reaction_id"] == failure.object_id),
                None,
            )
            if original is not None:
                profile_id = original["configuration"]["guard_profile_id"]
                profile_edit = next(
                    (
                        edit
                        for edit in additions
                        if edit.get("object_kind") == "guard_profile"
                        and edit.get("object_id") == profile_id
                        and edit.get("operation") in ("replace", "remove")
                    ),
                    None,
                )
                if profile_edit is not None and (
                    failure.params.get("reference_kind") == "guard_profile"
                    or failure.code == "conflict"
                    and failure.field_path == "/canonical_descriptor_configuration/guard_profile_id"
                ):
                    raise StagingFailure(failure.code, None, str(failure), failure.params).bind(
                        "layer5", "guard_profile", profile_id
                    ) from failure
        raise StagingFailure(
            failure.code,
            None,
            "Stored Layer-5 Reaction cannot be restaged",
            failure.params,
        ) from failure
    candidate = json.loads(result.record.definition_bytes)
    for definition in candidate["definitions"]:
        if definition["reaction_id"] in readded_reaction_ids:
            definition["configuration_generation_id"] = _successor_reaction_generation_id(
                definition, prior_generation_ids
            )
    retained_originals = [
        item for item in root["definitions"] if item["reaction_id"] not in removed_reaction_ids
    ]
    for original, compiled in zip(
        retained_originals,
        candidate["definitions"][: len(retained_originals)],
    ):
        reaction_id = original["reaction_id"]
        if reaction_id in replacements:
            compiled["configuration_generation_id"] = _successor_reaction_generation_id(
                compiled, prior_generation_ids
            )
        elif "configuration_generation_id" in original:
            compiled["configuration_generation_id"] = original["configuration_generation_id"]
        if "display_name" not in original and reaction_id not in renames:
            compiled.pop("display_name", None)
        if "group_label" not in original and reaction_id not in renames:
            compiled.pop("group_label", None)
    retained = {
        "layer": "layer5",
        "definitions": [
            original
            if original["reaction_id"] in replacements or original["reaction_id"] in renames
            else compiled
            for original, compiled in zip(
                retained_originals,
                candidate["definitions"][: len(retained_originals)],
            )
        ],
        "guard_profiles": [
            original
            if original["guard_profile_id"] in profile_replacements
            else next(
                item
                for item in candidate["guard_profiles"]
                if item["guard_profile_id"] == original["guard_profile_id"]
            )
            for original in root["guard_profiles"]
            if original["guard_profile_id"] not in removed_profile_ids
        ],
    }
    stored_fingerprint = sha256(stored.definition_bytes).hexdigest()
    expected_retained = {
        **root,
        "definitions": retained_originals,
        "guard_profiles": [
            item
            for item in root["guard_profiles"]
            if item["guard_profile_id"] not in removed_profile_ids
        ],
    }
    if canonical_json_bytes(retained) != canonical_json_bytes(
        expected_retained
    ) or stored.ref != LayerGenerationRef(
        "layer5", f"layer5-{stored_fingerprint}", stored_fingerprint
    ):
        raise StagingFailure(
            "conflict",
            None,
            "Stored Layer-5 Reaction differs from current core staging",
        )
    if not additions and not removed_reaction_ids:
        return StagedRoutineReactions(stage_layer_record(stored.ref, raw), result.reaction_ids)
    if (
        replacements
        or readded_reaction_ids
        or any("configuration_generation_id" in definition for definition in root["definitions"])
    ):
        encoded = canonical_json_bytes(candidate)
        fingerprint = sha256(encoded).hexdigest()
        return StagedRoutineReactions(
            stage_layer_record(
                LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint),
                candidate,
            ),
            result.reaction_ids,
        )
    return result


def restage_routine_reactions_with_invalidated(
    stored: StoredLayerDefinition,
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    labels: Mapping[str, Mapping[str, str]],
    additions: tuple[dict[str, object], ...],
    replaced_reaction_ids: frozenset[str],
    removed_reaction_ids: frozenset[str],
    renamed_reaction_ids: frozenset[str],
    invalidated_reaction_ids: frozenset[str],
    invalidated_profile_ids: frozenset[str],
    readded_reaction_ids: frozenset[str] = frozenset(),
    prior_generation_ids: Mapping[str, str] = MappingProxyType({}),
    capability_results: dict[str, dict[str, object]] | None = None,
) -> StagedRoutineReactions:
    """Retain invalidated active consumers while staging edited and valid ones."""
    archive = json.loads(stored.definition_bytes)
    if canonical_json_bytes(archive) != stored.definition_bytes:
        raise StagingFailure("invalid_value", None, "Layer-5 archive is not canonical")
    digest = sha256(stored.definition_bytes).hexdigest()
    if stored.ref != LayerGenerationRef("layer5", f"layer5-{digest}", digest):
        raise StagingFailure("conflict", None, "Stored Layer-5 fingerprint differs")
    retained = {
        "layer": "layer5",
        "definitions": [
            item
            for item in archive["definitions"]
            if item["reaction_id"] not in invalidated_reaction_ids
        ],
        "guard_profiles": [
            item
            for item in archive["guard_profiles"]
            if item["guard_profile_id"] not in invalidated_profile_ids
        ],
    }
    retained_bytes = canonical_json_bytes(retained)
    retained_digest = sha256(retained_bytes).hexdigest()
    valid = restage_routine_reactions(
        StoredLayerDefinition(
            LayerGenerationRef("layer5", f"layer5-{retained_digest}", retained_digest),
            retained_bytes,
        ),
        registry,
        semantic,
        labels,
        additions,
        replaced_reaction_ids,
        removed_reaction_ids,
        renamed_reaction_ids,
        readded_reaction_ids,
        prior_generation_ids,
        capability_results,
    )
    staged = json.loads(valid.record.definition_bytes)
    valid_definitions = {item["reaction_id"]: item for item in staged["definitions"]}
    valid_profiles = {item["guard_profile_id"]: item for item in staged.get("guard_profiles", ())}
    definitions = [
        item
        if item["reaction_id"] in invalidated_reaction_ids
        else valid_definitions.pop(item["reaction_id"])
        for item in archive["definitions"]
        if item["reaction_id"] not in removed_reaction_ids
    ]
    definitions.extend(valid_definitions.values())
    profiles = [
        item
        if item["guard_profile_id"] in invalidated_profile_ids
        else valid_profiles.pop(item["guard_profile_id"])
        for item in archive["guard_profiles"]
        if item["guard_profile_id"] in valid_profiles
        or item["guard_profile_id"] in invalidated_profile_ids
    ]
    profiles.extend(valid_profiles.values())
    validate_routine_catalog_names(definitions, registry, labels)
    merged = {"layer": "layer5", "definitions": definitions, "guard_profiles": profiles}
    encoded = canonical_json_bytes(merged)
    fingerprint = sha256(encoded).hexdigest()
    return StagedRoutineReactions(
        stage_layer_record(
            LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint), merged
        ),
        tuple(item["reaction_id"] for item in definitions),
    )
