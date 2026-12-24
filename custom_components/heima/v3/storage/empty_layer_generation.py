"""Canonical empty definition generations for the initially unconfigured owners."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from .layer_record import build_layer_record
from .read_composed_generation import StoredLayerDefinition
from .sqlite_composed_generation import StagedLayerRecord, stage_layer_record


def stage_empty_layer3_generation() -> StagedLayerRecord:
    """Stage the empty Layer-3 B record."""
    return build_layer_record("layer3", (), {}, {})


def restage_empty_layer3_generation(stored: StoredLayerDefinition) -> StagedLayerRecord:
    """Accept only the exact empty Layer-3 B record."""
    expected = stage_empty_layer3_generation()
    if stored.ref != expected.ref or stored.definition_bytes != expected.definition_bytes:
        raise ValueError("Stored empty Layer-3 generation differs from its staged definition")
    return expected


def stage_empty_layer5_generation() -> StagedLayerRecord:
    """Keep the empty Layer-5 archive until ARCH-2."""
    definition: dict[str, object] = {"layer": "layer5", "definitions": []}
    encoded = canonical_json_bytes(definition)
    fingerprint = sha256(encoded).hexdigest()
    ref = LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint)
    return stage_layer_record(ref, definition)


def restage_empty_layer5_generation(stored: StoredLayerDefinition) -> StagedLayerRecord:
    """Accept only the exact canonical empty Layer-5 archive."""
    expected = stage_empty_layer5_generation()
    if stored.ref != expected.ref or stored.definition_bytes != expected.definition_bytes:
        raise ValueError("Stored empty-owner generation differs from its staged definition")
    return expected
