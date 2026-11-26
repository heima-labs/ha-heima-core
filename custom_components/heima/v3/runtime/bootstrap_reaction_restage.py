"""Classify each stored Reaction against current core staging at bootstrap."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import LayerGenerationRef
from ..storage.read_composed_generation import StoredLayerDefinition
from .layer5_definition_json import encode_layer5_definition
from .registry_candidate import RegistryCandidate
from .routine_reaction_staging import stage_routine_reactions
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .staging_error import StagingFailure


@dataclass(frozen=True, slots=True)
class BootstrapReactionRestage:
    layer5: StoredLayerDefinition
    rejected: tuple[tuple[str, str], ...]
    mismatched: tuple[tuple[str, str], ...]


def classify_stored_reactions(
    stored: StoredLayerDefinition,
    registry: RegistryCandidate,
    semantic: StagedSemanticStaticCandidate,
    labels: Mapping[str, Mapping[str, str]],
    *,
    invalidated: frozenset[str],
    generation_ids: Mapping[str, str],
) -> BootstrapReactionRestage:
    """Test stored plans independently; remove only mismatches from the memory image."""
    archive = cast(dict[str, object], json.loads(stored.definition_bytes))
    definitions = cast(list[dict[str, object]], archive["definitions"])
    profiles = {
        cast(str, profile["guard_profile_id"]): profile
        for profile in cast(list[dict[str, object]], archive.get("guard_profiles", []))
    }
    rejected: list[tuple[str, str]] = []
    mismatched: list[tuple[str, str]] = []
    for original in definitions:
        reaction_id = cast(str, original["reaction_id"])
        if "layer5:" + reaction_id in invalidated:
            continue
        config = cast(dict[str, object], original["configuration"])
        profile = profiles[cast(str, config["guard_profile_id"])]
        edits: tuple[dict[str, object], ...] = (
            {
                "object_kind": "guard_profile",
                "object_id": profile["guard_profile_id"],
                "payload": encode_layer5_definition("guard_profile", profile),
            },
            {
                "object_kind": "reaction",
                "object_id": reaction_id,
                "payload": encode_layer5_definition("reaction", original),
            },
        )
        try:
            staged = stage_routine_reactions(edits, registry, semantic, labels)
        except StagingFailure as failure:
            rejected.append((reaction_id, failure.code))
            continue
        compiled = cast(
            dict[str, object], json.loads(staged.record.definition_bytes)["definitions"][0]
        )
        if (
            compiled["configuration"] != config
            or compiled["guard_profile_definition_fingerprint"]
            != original["guard_profile_definition_fingerprint"]
        ):
            continue
        if "configuration_generation_id" in original:
            compiled["configuration_generation_id"] = original["configuration_generation_id"]
        if "display_name" not in original:
            compiled.pop("display_name", None)
        if "group_label" not in original:
            compiled.pop("group_label", None)
        if compiled != original:
            mismatched.append((reaction_id, generation_ids[reaction_id]))
    if not mismatched:
        return BootstrapReactionRestage(stored, tuple(rejected), ())
    excluded = {reaction_id for reaction_id, _ in mismatched}
    trimmed = {
        **archive,
        "definitions": [
            definition for definition in definitions if definition["reaction_id"] not in excluded
        ],
    }
    encoded = canonical_json_bytes(trimmed)
    fingerprint = sha256(encoded).hexdigest()
    return BootstrapReactionRestage(
        StoredLayerDefinition(
            LayerGenerationRef("layer5", f"layer5-{fingerprint}", fingerprint), encoded
        ),
        tuple(rejected),
        tuple(mismatched),
    )
