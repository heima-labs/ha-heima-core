"""Canonical empty definition generations for the initially unconfigured owners."""

from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from .read_composed_generation import StoredLayerDefinition
from .sqlite_composed_generation import StagedLayerRecord, stage_layer_record

type EmptyOwnerLayer = Literal["layer3", "layer5", "layer6"]


def stage_empty_layer_generation(layer: EmptyOwnerLayer) -> StagedLayerRecord:
    """Validate and fingerprint the one empty definition set for an owner."""
    definition: dict[str, object] = {"layer": layer, "definitions": []}
    encoded = canonical_json_bytes(definition)
    fingerprint = sha256(encoded).hexdigest()
    ref = LayerGenerationRef(layer, f"{layer}-{fingerprint}", fingerprint)
    return stage_layer_record(ref, definition)


def restage_empty_layer_generation(stored: StoredLayerDefinition) -> StagedLayerRecord:
    """Accept only the exact canonical empty owner archive at restart."""
    layer = stored.ref.layer
    if layer not in ("layer3", "layer5", "layer6"):
        raise ValueError("Empty-owner restage needs Layer 3, 5 or 6")
    expected = stage_empty_layer_generation(layer)
    if stored.ref != expected.ref or stored.definition_bytes != expected.definition_bytes:
        raise ValueError("Stored empty-owner generation differs from its staged definition")
    return expected
