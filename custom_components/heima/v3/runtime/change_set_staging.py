"""Decode a configuration change set and stage its Layer-2 candidate."""

from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from .actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
    ActuatorDefaults,
    ActuatorDefinition,
)
from .core_formula_bootstrap import (
    build_initial_core_unit_registry,
    stage_core_registry_candidate,
)
from .declared_context_staging import GuestStayDefaults
from .fusion_staging import FusionRule
from .layer2_definition_json import decode_layer2_definition
from .object_diff import object_diff
from .person_staging import Person
from .registry_candidate import (
    RegistryCandidate,
    RegistryDefinitions,
    RegistryHASnapshot,
)
from .room_staging import Room
from .sensor_staging import SensorDefinition
from .staging_error import StagingFailure
from .topology_staging import Opening
from .zone_staging import Zone

_EDIT_FIELDS = frozenset(
    {
        "owner_layer",
        "object_kind",
        "object_id",
        "operation",
        "expected_fingerprint",
        "payload",
    }
)


@dataclass(frozen=True, slots=True)
class DecodedChangeSet:
    generation_id: str
    definitions: RegistryDefinitions
    changes: tuple[dict[str, object], ...]
    layer5_edits: tuple[dict[str, object], ...] = ()
    layer6_edits: tuple[dict[str, object], ...] = ()


def fingerprint_change_set(change_set: object) -> str:
    """Identify the exact request for idempotent operation matching."""
    return sha256(canonical_json_bytes(change_set)).hexdigest()


def _record(value: object, fields: frozenset[str], label: str) -> dict[str, object]:
    if type(value) is not dict:
        raise StagingFailure("invalid_type", None, f"{label} needs its complete field set")
    missing = fields - value.keys()
    if missing:
        path = f"/{next(iter(missing))}" if len(missing) == 1 else None
        raise StagingFailure("required", path, f"{label} needs its complete field set")
    if value.keys() != fields:
        raise StagingFailure("invalid_value", None, f"{label} needs its complete field set")
    return cast(dict[str, object], value)


def _string(value: object, label: str, path: str | None = None) -> str:
    if type(value) is not str:
        raise StagingFailure("invalid_type", path, f"{label} needs a string")
    return value


def room_from_edit(raw: object) -> Room:
    edit = _record(raw, _EDIT_FIELDS, "Edit")
    if (edit["owner_layer"], edit["object_kind"], edit["operation"]) != (
        "layer2",
        "room",
        "add",
    ):
        raise StagingFailure("unsupported", None, "This validator accepts a Layer-2 Room add")
    if edit["expected_fingerprint"] is not None:
        raise StagingFailure("invalid_value", None, "A Room add has no expected fingerprint")
    room = cast(Room, decode_layer2_definition("room", edit["payload"]))
    if room.room_id != edit["object_id"]:
        raise StagingFailure("conflict", "/room_id", "Room edit id differs from its definition")
    return room


def _opening(value: object) -> Opening:
    return cast(Opening, decode_layer2_definition("opening", value))


def _zone(value: object) -> Zone:
    return cast(Zone, decode_layer2_definition("zone", value))


def _sensor(value: object) -> SensorDefinition:
    return cast(SensorDefinition, decode_layer2_definition("sensor", value))


def _actuator(value: object) -> ActuatorDefinition:
    return cast(ActuatorDefinition, decode_layer2_definition("actuator", value))


def _person(value: object) -> Person:
    return cast(Person, decode_layer2_definition("person", value))


def _physical_fusion(value: object) -> FusionRule:
    return cast(FusionRule, decode_layer2_definition("fusion_rule", value))


def decode_change_set(change_set: object, *, target_edit: object | None = None) -> DecodedChangeSet:
    """Decode the supported Layer-2 additions once before HA snapshot staging."""
    if target_edit is not None and (
        type(change_set) is not dict or type(change_set.get("edits")) is not list
    ):
        raise StagingFailure("required", None, "Edit validation needs the session change set")
    envelope = _record(
        change_set, frozenset({"base_composed_generation_id", "edits"}), "Change set"
    )
    if envelope["base_composed_generation_id"] is not None:
        raise StagingFailure("conflict", None, "First-install change set base must be null")
    raw_edits = envelope["edits"]
    if type(raw_edits) is not list:
        raise StagingFailure("invalid_type", None, "Change set edits need an array")
    if target_edit is not None and target_edit not in raw_edits:
        raise StagingFailure(
            "unknown_reference",
            None,
            "Edited object is absent from the session change set",
        )
    rooms: list[Room] = []
    zones: list[Zone] = []
    openings: list[Opening] = []
    sensors: list[SensorDefinition] = []
    fusions: list[FusionRule] = []
    actuators: list[ActuatorDefinition] = []
    persons: list[Person] = []
    actuator_defaults: ActuatorDefaults | None = None
    keys: list[tuple[str, str, str]] = []
    changes: list[dict[str, object]] = []
    layer5_edits: list[dict[str, object]] = []
    layer6_edits: list[dict[str, object]] = []
    for raw_edit in raw_edits:
        try:
            edit = _record(raw_edit, _EDIT_FIELDS, "Edit")
            if (
                edit["owner_layer"] not in ("layer2", "layer5", "layer6")
                or edit["operation"] != "add"
            ):
                raise StagingFailure(
                    "unsupported",
                    None,
                    "First-install change set accepts supported additions",
                )
            if edit["expected_fingerprint"] is not None:
                raise StagingFailure("invalid_value", None, "An add has no expected fingerprint")
            kind = _string(edit["object_kind"], "Object kind")
            object_id = _string(edit["object_id"], "Object id")
            layer = _string(edit["owner_layer"], "Owner layer")
            keys.append((layer, kind, object_id))
            if layer == "layer6":
                if kind != "recipient":
                    raise StagingFailure("unsupported", "/object_kind", "Unsupported Layer-6 kind")
                from .layer6_recipient_staging import decode_recipient

                decode_recipient(edit["payload"], object_id)
                layer6_edits.append(edit)
            elif layer == "layer5":
                if kind not in ("reaction", "guard_profile"):
                    raise StagingFailure(
                        "unsupported",
                        None,
                        "First-install Layer-5 edit kind is not supported",
                    )
                if type(edit["payload"]) is not dict:
                    raise StagingFailure(
                        "invalid_type", None, "Layer-5 edit payload needs an object"
                    )
                layer5_edits.append(edit)
            elif kind == "room":
                rooms.append(room_from_edit(raw_edit))
            elif kind == "actuator_defaults":
                if object_id != "actuator_defaults":
                    raise StagingFailure(
                        "conflict", "/object_id", "Actuator defaults use the singleton id"
                    )
                actuator_defaults = cast(
                    ActuatorDefaults, decode_layer2_definition(kind, edit["payload"])
                )
            elif kind == "opening":
                opening = _opening(edit["payload"])
                if opening.opening_id != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/opening_id",
                        "Opening edit id differs from its definition",
                    )
                openings.append(opening)
            elif kind == "zone":
                zone = _zone(edit["payload"])
                if zone.zone_id != object_id:
                    raise StagingFailure(
                        "conflict", "/zone_id", "Zone edit id differs from its definition"
                    )
                zones.append(zone)
            elif kind == "sensor":
                sensor = _sensor(edit["payload"])
                if sensor.sensor_id != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/sensor_id",
                        "Sensor edit id differs from its definition",
                    )
                sensors.append(sensor)
            elif kind == "fusion_rule":
                fusion = _physical_fusion(edit["payload"])
                if fusion.fusion_id != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/fusion_id",
                        "Fusion edit id differs from its definition",
                    )
                fusions.append(fusion)
            elif kind == "actuator":
                actuator = _actuator(edit["payload"])
                if actuator.actuator_id != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/actuator_id",
                        "Actuator edit id differs from its definition",
                    )
                actuators.append(actuator)
            elif kind == "person":
                person = _person(edit["payload"])
                if person.ha_person_id != object_id:
                    raise StagingFailure(
                        "conflict",
                        "/ha_person_id",
                        "Person edit id differs from its definition",
                    )
                persons.append(person)
            else:
                raise StagingFailure(
                    "unsupported", None, "First-install edit kind is not yet supported"
                )
        except StagingFailure as failure:
            raise failure.bind_edit(raw_edit) from failure
        changes.append(
            object_diff(edit["owner_layer"], kind, object_id, "add", None, edit["payload"])
        )
    canonical_keys = sorted(set(keys))
    if keys != canonical_keys:
        order_failure = StagingFailure(
            "duplicate", None, "Change set edits need canonical unique order"
        )
        offending = next(
            (
                index
                for index, key in enumerate(keys)
                if index >= len(canonical_keys) or key != canonical_keys[index]
            ),
            0,
        )
        if keys[offending][0:2] == ("layer6", "recipient") and keys.count(keys[offending]) > 1:
            order_failure.field_path = "/recipient_id"
        raise order_failure.bind_edit(raw_edits[offending])
    digest = fingerprint_change_set(envelope)
    definitions = RegistryDefinitions(
        tuple(rooms),
        tuple(zones),
        (),
        tuple(openings),
        tuple(persons),
        tuple(sensors),
        tuple(fusions),
        tuple(actuators),
        (),
        GuestStayDefaults(()),
        actuator_defaults=actuator_defaults,
    )
    return DecodedChangeSet(
        f"layer2-{digest}", definitions, tuple(changes), tuple(layer5_edits), tuple(layer6_edits)
    )


def stage_change_set(decoded: DecodedChangeSet, snapshot: RegistryHASnapshot) -> RegistryCandidate:
    """Stage the decoded candidate against one frozen HA snapshot."""
    return stage_core_registry_candidate(
        decoded.generation_id,
        decoded.definitions,
        snapshot,
        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
        core_unit_registry=build_initial_core_unit_registry(),
    )
