"""The stored Layer-2 record boundary and its typed registry view."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from ..storage.layer_record import LayerRecordFrame, layer_record_definition, read_layer_record
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import StagedLayerRecord
from .actuator_staging import ActuatorDefaults
from .declared_context_staging import GuestStayDefaults
from .ha_inventory_snapshot import HaInventorySnapshot, ReconciliationHold
from .layer2_definition_json import (
    decode_layer2_definition,
    decode_layer2_input,
    encode_layer2_definition,
    encode_layer2_input,
)
from .numeric_interpretation import CoreUnitConversionRegistry
from .read_binding_inventory import StateReadBinding
from .registry_candidate import RegistryCandidate, RegistryDefinitions
from .sensor_staging import SensorDefinition

_KINDS = {
    "room": ("rooms", "room_id"),
    "opening": ("openings", "opening_id"),
    "zone": ("zones", "zone_id"),
    "zone_role_binding": ("zone_roles", "role"),
    "person": ("persons", "ha_person_id"),
    "declared_context_source": ("declared_context_sources", "fact_type"),
    "sensor": ("sensors", "sensor_id"),
    "fusion_rule": ("fusions", "fusion_id"),
    "actuator": ("actuators", "actuator_id"),
    "derivation_exclusion": ("derivation_exclusions", "key"),
    "reconciliation_hold": ("reconciliation_holds", "object_id"),
    "derivation_answer": ("derivation_answers", "key"),
    "guest_stay_defaults": ("guest_stay_defaults", ""),
    "actuator_defaults": ("actuator_defaults", ""),
}
_INPUTS = {"inventory_snapshot", "person_sources", "generated_stability"}
_EXECUTION = {"persons", "sensors", "fusions", "actuators", "core_producers"}
_DROPPABLE = {"room", "zone", "opening", "person", "sensor", "fusion_rule", "actuator"}


def _object_id(kind: str, value: object) -> str:
    if kind == "reconciliation_hold":
        hold = cast(ReconciliationHold, value)
        return f"{hold.object_kind}:{hold.object_id}"
    field = _KINDS[kind][1]
    if not field:
        return kind
    key = getattr(value, field)
    return f"{key.source}:{key.source_id}" if field == "key" else cast(str, key)


@dataclass(frozen=True, slots=True)
class Layer2Record:
    ref: LayerGenerationRef
    frame: LayerRecordFrame
    definition_bytes: bytes


def build_layer2_definition(
    definitions: RegistryDefinitions, candidate: RegistryCandidate
) -> dict[str, object]:
    """Encode staged definitions while keeping the caller's Layer-2 generation id."""
    objects: list[tuple[str, str, dict[str, object], dict[str, object]]] = []
    for kind, (field, _) in _KINDS.items():
        values = getattr(definitions, field)
        if kind in ("guest_stay_defaults", "actuator_defaults"):
            values = () if values is None else (values,)
        for value in values:
            objects.append(
                (kind, _object_id(kind, value), encode_layer2_definition(kind, value), {})
            )
    core_producers: dict[str, str] = {}
    for record in candidate.core_household_records:
        producer_id = record.core_producer_id
        digest = record.signature.execution_fingerprint
        if not producer_id or producer_id in core_producers:
            raise ValueError("Registry core producer id is empty or duplicated")
        if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
            raise ValueError("Registry core producer fingerprint must be SHA-256 hex")
        core_producers[producer_id] = digest
    return layer_record_definition(
        "layer2",
        objects,
        {name: encode_layer2_input(name, getattr(definitions, name)) for name in sorted(_INPUTS)},
        {
            "resolved_execution": {
                "persons": candidate.persons.semantic_fingerprints,
                "sensors": candidate.sensors.semantic_fingerprints,
                "fusions": candidate.fusions.semantic_fingerprints,
                "actuators": candidate.actuators.semantic_fingerprints,
                "core_producers": core_producers,
            }
        },
    )


def read_layer2_record(stored: StoredLayerDefinition | StagedLayerRecord) -> Layer2Record:
    """Validate the complete stored frame before exposing any Layer-2 view."""
    LayerGenerationRef.__post_init__(stored.ref)
    frame = read_layer_record(stored, "layer2")
    if sha256(stored.definition_bytes).hexdigest() != stored.ref.definition_fingerprint:
        raise ValueError("Layer-2 record fingerprint differs from its bytes")
    guest_defaults_present = False
    for item in frame.objects:
        if item.object_kind not in _KINDS:
            raise ValueError("Layer-2 record has unknown object kind")
        value = decode_layer2_definition(item.object_kind, item.definition)
        if item.object_id != _object_id(item.object_kind, value):
            raise ValueError("Layer-2 record object id differs from definition")
        if item.assigned:
            raise ValueError("Layer-2 record object assigned must be empty")
        if item.object_kind == "guest_stay_defaults":
            guest_defaults_present = True
    # Each defaults kind has a fixed object id, so the frame's unique-id check
    # already rejects a second defaults object.
    if not guest_defaults_present:
        raise ValueError("Layer-2 record has invalid defaults count")
    if set(frame.inputs) != _INPUTS:
        raise ValueError("Layer-2 record has invalid inputs")
    for name in _INPUTS:
        decode_layer2_input(name, frame.inputs[name])
    if set(frame.assigned) != {"resolved_execution"}:
        raise ValueError("Layer-2 record has invalid assigned fields")
    execution = frame.assigned["resolved_execution"]
    if type(execution) is not dict or set(execution) != _EXECUTION:
        raise ValueError("Layer-2 record has invalid execution fields")
    for name, fingerprints in execution.items():
        if type(fingerprints) is not dict or any(
            type(identifier) is not str
            or (name == "core_producers" and not identifier)
            or type(digest) is not str
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
            for identifier, digest in fingerprints.items()
        ):
            raise ValueError("Layer-2 record has invalid execution fingerprint map")
    return Layer2Record(stored.ref, frame, stored.definition_bytes)


def layer2_objects(
    record: Layer2Record,
    kind: str,
    *,
    staged_source_units: Mapping[str, str] | None = None,
    unit_registry: CoreUnitConversionRegistry | None = None,
) -> tuple[object, ...]:
    return tuple(
        decode_layer2_definition(
            kind,
            item.definition,
            staged_source_units=staged_source_units,
            unit_registry=unit_registry,
        )
        for item in record.frame.objects
        if item.object_kind == kind
    )


def layer2_input(record: Layer2Record, name: str) -> object:
    return decode_layer2_input(name, record.frame.inputs[name])


def stored_state_source_units(record: Layer2Record) -> dict[str, str]:
    units: dict[str, str] = {}
    for sensor in cast(tuple[SensorDefinition, ...], layer2_objects(record, "sensor")):
        unit = sensor.sensor_input.unit_contract
        if unit is None:
            continue
        if unit.source_unit_authority != "ha_state_metadata":
            continue
        # A staged HA-metadata unit contract always has a state binding.
        binding = cast(StateReadBinding, sensor.sensor_input.read.binding)
        units[binding.entity_id] = unit.source_unit
    return units


def layer2_definitions(
    record: Layer2Record,
    *,
    staged_source_units: Mapping[str, str] | None = None,
    unit_registry: CoreUnitConversionRegistry | None = None,
) -> RegistryDefinitions:
    values = {
        kind: layer2_objects(
            record, kind, staged_source_units=staged_source_units, unit_registry=unit_registry
        )
        for kind in _KINDS
    }
    return RegistryDefinitions(
        cast(tuple, values["room"]),
        cast(tuple, values["zone"]),
        cast(tuple, values["zone_role_binding"]),
        cast(tuple, values["opening"]),
        cast(tuple, values["person"]),
        cast(tuple, values["sensor"]),
        cast(tuple, values["fusion_rule"]),
        cast(tuple, values["actuator"]),
        cast(tuple, values["declared_context_source"]),
        cast(GuestStayDefaults, values["guest_stay_defaults"][0]),
        cast(dict, layer2_input(record, "generated_stability")),
        cast(tuple, layer2_input(record, "person_sources")),
        cast(ActuatorDefaults, values["actuator_defaults"][0])
        if values["actuator_defaults"]
        else None,
        cast(HaInventorySnapshot, layer2_input(record, "inventory_snapshot")),
        cast(tuple, values["derivation_answer"]),
        cast(tuple, values["reconciliation_hold"]),
        cast(tuple, values["derivation_exclusion"]),
    )


def drop_layer2_record_object(record: Layer2Record, kind: str, object_id: str) -> Layer2Record:
    if kind not in _DROPPABLE:
        raise ValueError("Layer-2 object kind cannot be dropped")
    retained = tuple(
        item
        for item in record.frame.objects
        if (item.object_kind, item.object_id) != (kind, object_id)
    )
    if len(retained) != len(record.frame.objects) - 1:
        raise ValueError("Rejected archived object has no unique declaration")
    inputs = dict(record.frame.inputs)
    if kind == "person":
        sources = cast(tuple, layer2_input(record, "person_sources"))
        inputs["person_sources"] = encode_layer2_input(
            "person_sources",
            tuple(source for source in sources if source.ha_person_id != object_id),
        )
    frame = replace(record.frame, objects=retained, inputs=inputs)
    definition = layer_record_definition(
        "layer2",
        ((item.object_kind, item.object_id, item.definition, item.assigned) for item in retained),
        inputs,
        frame.assigned,
    )
    return replace(record, frame=frame, definition_bytes=canonical_json_bytes(definition))
