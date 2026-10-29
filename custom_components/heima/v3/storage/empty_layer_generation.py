"""Canonical empty definition generations for the initially unconfigured owners."""

from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from .sqlite_composed_generation import StagedLayerRecord, stage_layer_record

type EmptyOwnerLayer = Literal["layer3", "layer5", "layer6"]


def stage_empty_layer_generation(layer: EmptyOwnerLayer) -> StagedLayerRecord:
    """Validate and fingerprint the one empty definition set for an owner."""
    definition: dict[str, object] = {"layer": layer, "definitions": []}
    encoded = canonical_json_bytes(definition)
    fingerprint = sha256(encoded).hexdigest()
    ref = LayerGenerationRef(layer, f"{layer}-{fingerprint}", fingerprint)
    return stage_layer_record(ref, definition)
