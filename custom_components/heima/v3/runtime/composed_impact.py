"""Canonical reviewed impact record for a candidate composed generation."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef

type ImpactClassification = Literal["breaking", "semantic_only"]
_LAYERS = ("layer2", "layer3", "layer4", "layer5", "layer6")
_CONSUMER_LAYERS = (*_LAYERS, "layer7")


@dataclass(frozen=True, slots=True)
class ComposedImpactEntry:
    layer: str
    consumer_id: str
    classification: ImpactClassification
    cause: str

    def __post_init__(self) -> None:
        if self.layer not in _CONSUMER_LAYERS:
            raise ValueError("Impact consumer has an unknown layer")
        if self.classification not in ("breaking", "semantic_only"):
            raise ValueError("Impact entry has an unknown classification")
        for value in (self.consumer_id, self.cause):
            if type(value) is not str or not value:
                raise ValueError("Impact consumer id and cause must be nonempty strings")
            canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class ComposedImpactRecord:
    base_composed_generation_id: str | None
    candidate_layers: tuple[LayerGenerationRef, ...]
    entries: tuple[ComposedImpactEntry, ...]
    fingerprint: str

    @property
    def requires_confirmation(self) -> bool:
        return bool(self.entries)


def stage_composed_impact(
    base_composed_generation_id: str | None,
    candidate_layers: tuple[LayerGenerationRef, ...],
    entries: tuple[ComposedImpactEntry, ...],
) -> ComposedImpactRecord:
    """Bind a preview to its base, candidate fingerprints and ordered causes."""
    if base_composed_generation_id is not None:
        if type(base_composed_generation_id) is not str or not base_composed_generation_id:
            raise ValueError("Impact base needs a nonempty generation id")
        canonical_json_bytes(base_composed_generation_id)
    if (
        type(candidate_layers) is not tuple
        or tuple(ref.layer if type(ref) is LayerGenerationRef else None for ref in candidate_layers)
        != _LAYERS
    ):
        raise ValueError("Impact candidate needs five canonical layer references")
    for ref in candidate_layers:
        LayerGenerationRef.__post_init__(ref)
    if type(entries) is not tuple or any(
        type(entry) is not ComposedImpactEntry for entry in entries
    ):
        raise TypeError("Impact entries need immutable concrete records")
    for entry in entries:
        ComposedImpactEntry.__post_init__(entry)
    ordered = tuple(
        sorted(entries, key=lambda e: (e.layer, e.consumer_id, e.classification, e.cause))
    )
    if len(set(ordered)) != len(ordered):
        raise ValueError("Impact record repeats a consumer cause")
    encoded = canonical_json_bytes(
        {
            "base_composed_generation_id": base_composed_generation_id,
            "candidate_layer_fingerprints": tuple(
                {"layer": ref.layer, "fingerprint": ref.definition_fingerprint}
                for ref in candidate_layers
            ),
            "impact_entries": ordered,
        }
    )
    return ComposedImpactRecord(
        base_composed_generation_id,
        candidate_layers,
        ordered,
        sha256(encoded).hexdigest(),
    )


def validate_composed_impact_confirmation(
    active_composed_generation_id: str | None,
    impact: ComposedImpactRecord,
    reviewed_fingerprint: str | None,
) -> None:
    """Check preview freshness and the fingerprint reviewed for a risky commit."""
    if type(impact) is not ComposedImpactRecord:
        raise TypeError("Impact confirmation requires a staged impact record")
    if active_composed_generation_id is not None and (
        type(active_composed_generation_id) is not str or not active_composed_generation_id
    ):
        raise ValueError("Active composed generation id must be nonempty")
    if reviewed_fingerprint is not None and type(reviewed_fingerprint) is not str:
        raise TypeError("Reviewed impact fingerprint must be a string")
    expected = stage_composed_impact(
        impact.base_composed_generation_id, impact.candidate_layers, impact.entries
    )
    if expected != impact:
        raise ValueError("Impact record differs from its canonical preview")
    if active_composed_generation_id != impact.base_composed_generation_id:
        raise ValueError("Impact preview base is no longer active")
    if impact.requires_confirmation and reviewed_fingerprint is None:
        raise ValueError("Impact preview requires administrator confirmation")
    if reviewed_fingerprint is not None and reviewed_fingerprint != impact.fingerprint:
        raise ValueError("Reviewed impact fingerprint differs from current preview")
