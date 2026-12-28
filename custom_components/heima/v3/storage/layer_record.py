"""Canonical layer record frame and its stored trust boundary."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import ConfigurationLayer, LayerGenerationRef
from .read_composed_generation import StoredLayerDefinition
from .sqlite_composed_generation import StagedLayerRecord, stage_layer_record


@dataclass(frozen=True, slots=True)
class LayerObject:
    object_kind: str
    object_id: str
    definition: dict[str, object]
    assigned: dict[str, object]


@dataclass(frozen=True, slots=True)
class LayerRecordFrame:
    layer: str
    objects: tuple[LayerObject, ...]
    inputs: dict[str, object]
    assigned: dict[str, object]


def build_layer_record(
    layer: ConfigurationLayer,
    objects: Iterable[tuple[str, str, dict[str, object], dict[str, object]]],
    inputs: dict[str, object],
    assigned: dict[str, object],
) -> StagedLayerRecord:
    """Sort object identities and derive the L3/L5/L6 content identity."""
    definition = layer_record_definition(layer, objects, inputs, assigned)
    fingerprint = sha256(canonical_json_bytes(definition)).hexdigest()
    return stage_layer_record(
        LayerGenerationRef(layer, f"{layer}-{fingerprint}", fingerprint), definition
    )


def layer_record_definition(
    layer: ConfigurationLayer,
    objects: Iterable[tuple[str, str, dict[str, object], dict[str, object]]],
    inputs: dict[str, object],
    assigned: dict[str, object],
) -> dict[str, object]:
    """Assemble the shared canonical frame without choosing a generation id."""
    ordered = sorted(objects, key=lambda item: (item[0], item[1]))
    if any(not kind or not object_id for kind, object_id, _, _ in ordered):
        raise ValueError("Layer record object identities must be non-empty")
    if len({(kind, object_id) for kind, object_id, _, _ in ordered}) != len(ordered):
        raise ValueError("Layer record object identities must be unique")
    definition: dict[str, object] = {
        "layer": layer,
        "objects": [
            {
                "object_kind": kind,
                "object_id": object_id,
                "definition": payload,
                "assigned": object_assigned,
            }
            for kind, object_id, payload, object_assigned in ordered
        ],
        "inputs": inputs,
        "assigned": assigned,
    }
    return definition


def read_layer_record(
    stored: StoredLayerDefinition | StagedLayerRecord, expected_layer: str
) -> LayerRecordFrame:
    """Validate the common frame before a layer decodes its object definitions."""
    raw = json.loads(stored.definition_bytes)
    if type(raw) is not dict or set(raw) != {"layer", "objects", "inputs", "assigned"}:
        raise ValueError("Stored layer record has invalid frame")
    if raw["layer"] != expected_layer or stored.ref.layer != expected_layer:
        raise ValueError("Stored layer record has wrong layer")
    if (
        type(raw["objects"]) is not list
        or type(raw["inputs"]) is not dict
        or type(raw["assigned"]) is not dict
    ):
        raise ValueError("Stored layer record has invalid fields")
    objects: list[LayerObject] = []
    previous: tuple[str, str] | None = None
    for row in raw["objects"]:
        if type(row) is not dict or set(row) != {
            "object_kind",
            "object_id",
            "definition",
            "assigned",
        }:
            raise ValueError("Stored layer record has invalid object")
        kind, object_id = row["object_kind"], row["object_id"]
        if type(kind) is not str or not kind or type(object_id) is not str or not object_id:
            raise ValueError("Stored layer record has invalid object identity")
        if type(row["definition"]) is not dict or type(row["assigned"]) is not dict:
            raise ValueError("Stored layer record has invalid object payload")
        identity = (kind, object_id)
        if previous is not None and identity <= previous:
            raise ValueError("Stored layer record objects are not strictly ordered")
        previous = identity
        objects.append(LayerObject(kind, object_id, row["definition"], row["assigned"]))
    return LayerRecordFrame(
        expected_layer,
        tuple(objects),
        cast(dict[str, object], raw["inputs"]),
        cast(dict[str, object], raw["assigned"]),
    )
