"""Stage one complete composition candidate for change-set preview."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from types import MappingProxyType
from typing import Any, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import FactSourceFingerprint
from ..contracts.generations import ComposedGenerationManifest
from ..contracts.instants import format_instant
from ..contracts.location import Location
from ..storage.empty_layer_generation import stage_empty_layer_generation
from ..storage.read_composed_generation import StoredLayerDefinition
from ..storage.sqlite_composed_generation import (
    StagedLayerRecord,
    stage_layer2_registry_record,
    stage_layer4_semantic_record,
)
from ..storage.sqlite_reaction_governance import RetainedReactionRoots
from .composed_impact import (
    ComposedImpactEntry,
    ComposedImpactRecord,
    stage_composed_impact,
)
from .composed_semantic_state_generation import (
    assemble_composed_semantic_state_generation,
)
from .layer2_actuator_registrations import layer2_actuator_channel_registrations
from .layer2_fusion_registrations import layer2_fusion_registrations
from .layer2_sensor_registrations import layer2_sensor_registrations
from .layer5_definition_json import decode_layer5_definition
from .layer5_invalidations import layer5_invalidations
from .layer6_recipient_staging import Layer6Generation, stage_layer6_recipients
from .producer_staging import StaticStateClaim
from .reaction_consumer_impact import compare_reaction_consumer_impacts
from .reaction_decision_claims import reaction_decision_claims
from .registry_candidate import RegistryCandidate
from .routine_reaction_staging import (
    restage_routine_reactions,
    restage_routine_reactions_with_invalidated,
    stage_routine_reactions,
)
from .semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from .semantic_input_consumer_impact import compare_semantic_input_impacts
from .semantic_state_generation_staging import stage_semantic_state_generation
from .semantic_static_candidate import (
    StagedSemanticStaticCandidate,
    stage_semantic_static_candidate,
)
from .staging_error import StagingWarning
from .state_producers import (
    FixedStateProducerRegistration,
    PreparedStateProducerGeneration,
)


@dataclass(frozen=True, slots=True)
class ChangeSetPreview:
    registry: RegistryCandidate
    semantic: StagedSemanticStaticCandidate
    records: tuple[StagedLayerRecord, ...]
    layer6: Layer6Generation
    impact: ComposedImpactRecord
    producers: PreparedStateProducerGeneration
    labels: Mapping[str, Mapping[str, str]]
    layer5_edits: tuple[dict[str, object], ...]
    layer6_edits: tuple[dict[str, object], ...]
    notify_services: frozenset[str]
    replaced_reaction_ids: frozenset[str]
    replaced_guard_profile_ids: frozenset[str]
    readded_reaction_ids: frozenset[str]
    readded_guard_profile_ids: frozenset[str]
    retained_roots: RetainedReactionRoots
    removed_reaction_ids: frozenset[str]
    renamed_reaction_ids: frozenset[str]
    current_invalidated: frozenset[str]
    warnings: tuple[StagingWarning, ...] = ()


CORE_OCCUPANCY_VERSIONS = {"room_occupancy": 1, "casa_occupancy": 1}


def _same_safe_targets(current: dict[str, Any], other: dict[str, Any]) -> bool:
    from .light_state_translation import compiled_light_variant

    def by_channel(definition: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        return {
            (item["member"]["actuator_id"], item["member"]["controlled_channel"]): item
            for item in definition["compiled_bundle"]
        }

    first, second = by_channel(current), by_channel(other)
    for key in first.keys() & second.keys():
        left, right = first[key], second[key]
        if compiled_light_variant(left) != "safe_direction":
            return False
        if compiled_light_variant(right) != "safe_direction":
            return False
        if left["target"] != right["target"]:
            return False
        if left["targeted_facets"] != right["targeted_facets"]:
            return False
    return True


def _overlap_warnings(
    layer5: StagedLayerRecord, edits: tuple[dict[str, object], ...]
) -> tuple[StagingWarning, ...]:
    """Report candidate direct Reactions that may claim one channel together."""
    definitions = json.loads(layer5.definition_bytes)["definitions"]
    by_id = {definition["reaction_id"]: definition for definition in definitions}
    warnings: list[StagingWarning] = []
    for edit in edits:
        if edit["object_kind"] != "reaction":
            continue
        if edit["operation"] == "remove":
            continue
        reaction_id = cast(str, edit["object_id"])
        current = by_id[reaction_id]
        config = current["configuration"]
        channels = {
            (item["member"]["actuator_id"], item["member"]["controlled_channel"])
            for item in current["compiled_bundle"]
        }
        envelope = config["canonical_envelope"]
        selected = {
            axis["slot_id"]: {
                cell["axis_values"][index]["value"] for cell in envelope["supported_cells"]
            }
            for index, axis in enumerate(envelope["axes"])
        }
        for other_id, other in by_id.items():
            if other_id == reaction_id:
                continue
            if other["configuration"]["trigger"] != config["trigger"]:
                continue
            other_channels = {
                (item["member"]["actuator_id"], item["member"]["controlled_channel"])
                for item in other["compiled_bundle"]
            }
            if not channels & other_channels:
                continue
            other_envelope = other["configuration"]["canonical_envelope"]
            other_selected = {
                axis["slot_id"]: {
                    cell["axis_values"][index]["value"]
                    for cell in other_envelope["supported_cells"]
                }
                for index, axis in enumerate(other_envelope["axes"])
            }
            if any(
                not buckets & other_selected[slot]
                for slot, buckets in selected.items()
                if slot in other_selected
            ):
                continue
            if _same_safe_targets(current, other):
                continue
            warnings.append(
                StagingWarning(
                    "layer5",
                    "reaction",
                    reaction_id,
                    "/canonical_envelope",
                    "overlap",
                    {"reference_kind": "reaction", "reference_id": other_id},
                )
            )
    return tuple(warnings)


def core_occupancy_definitions(
    registry: RegistryCandidate,
) -> tuple[SemanticResolverDefinition, ...]:
    """Bind each staged physical conclusion to its exact core semantic claim."""
    definitions: list[SemanticResolverDefinition] = []
    for rule in registry.fusions.rules:
        if rule.produces != "occupancy.physical" or rule.where.scope not in (
            "room",
            "casa",
        ):
            continue
        kind = "room_occupancy" if rule.where.scope == "room" else "casa_occupancy"
        suffix = str(rule.where.room_id) if rule.where.scope == "room" else "casa"
        definitions.append(
            SemanticResolverDefinition(
                kind + ":" + suffix,
                kind,
                Location(rule.where.scope, room_id=rule.where.room_id),
                (),
                (SemanticInputBinding("physical", "layer2", rule.produces, rule.where),),
                (),
                True,
            )
        )
    if registry.fusions.initial_casa_unavailable_claim is not None:
        casa = Location("casa")
        definitions.append(
            SemanticResolverDefinition(
                "casa_occupancy:casa",
                "casa_occupancy",
                casa,
                (),
                (SemanticInputBinding("physical", "layer2", "occupancy.physical", casa),),
                (),
                True,
            )
        )
    return tuple(definitions)


def stage_change_set_preview(
    registry: RegistryCandidate,
    *,
    labels: Mapping[str, Mapping[str, str]],
    active: ChangeSetPreview | None = None,
    manifest: ComposedGenerationManifest | None = None,
    stored_impact: ComposedImpactRecord | None = None,
    layer5_edits: tuple[dict[str, object], ...] = (),
    layer6_edits: tuple[dict[str, object], ...] = (),
    notify_services: frozenset[str] = frozenset(),
    stored_layer5: StoredLayerDefinition | None = None,
    stored_layer6: StoredLayerDefinition | None = None,
    bootstrap_layer6: bool = False,
    base_composed_generation_id: str | None = None,
    current_invalidated: frozenset[str] | None = None,
    retained_roots: RetainedReactionRoots | None = None,
    bootstrap_impact_entries: tuple[ComposedImpactEntry, ...] = (),
    bootstrap_layer4_generation_id: str | None = None,
    capability_results: dict[str, dict[str, object]] | None = None,
) -> ChangeSetPreview:
    """Complete five-layer empty-owner staging without installing a pointer."""
    semantic = stage_semantic_static_candidate(
        registry,
        core_occupancy_definitions(registry),
        core_versions=CORE_OCCUPANCY_VERSIONS,
        indirect_contracts=(),
    )
    layer2 = stage_layer2_registry_record(registry)
    layer3 = stage_empty_layer_generation("layer3")
    layer4 = stage_layer4_semantic_record(
        bootstrap_layer4_generation_id or f"layer4-{semantic.generation_fingerprint}", semantic
    )
    replaced_reaction_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "reaction" and edit.get("operation") == "replace"
    )
    roots = retained_roots or RetainedReactionRoots(MappingProxyType({}), frozenset())
    replaced_guard_profile_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "guard_profile" and edit.get("operation") == "replace"
    )
    readded_reaction_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "reaction"
        and edit.get("operation") == "add"
        and edit["object_id"] in roots.reactions
    )
    readded_guard_profile_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "guard_profile"
        and edit.get("operation") == "add"
        and edit["object_id"] in roots.guard_profiles
    )
    removed_reaction_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "reaction" and edit.get("operation") == "remove"
    )
    renamed_reaction_ids = frozenset(
        str(edit["object_id"])
        for edit in layer5_edits
        if edit.get("object_kind") == "reaction" and edit.get("operation") == "rename"
    )
    previous_invalidated = (
        current_invalidated
        if current_invalidated is not None
        else active.current_invalidated
        if active is not None
        else frozenset()
    )
    impact_entries: tuple[ComposedImpactEntry, ...] = bootstrap_impact_entries
    if active is not None:
        if bootstrap_impact_entries:
            raise ValueError("Bootstrap impact entries need an inactive composition")
        layer4_impacts = compare_semantic_input_impacts(
            active.semantic, semantic, active.registry, registry
        )
        impact_entries = (
            *layer4_impacts,
            *compare_reaction_consumer_impacts(
                active.records[3],
                active.registry,
                active.semantic,
                registry,
                semantic,
                directly_edited_ids=(
                    replaced_reaction_ids | removed_reaction_ids | renamed_reaction_ids
                ),
                impacted_layer4_ids=frozenset(entry.consumer_id for entry in layer4_impacts),
                invalidated_ids=previous_invalidated,
                replaced_guard_profiles={
                    str(edit["object_id"]): decode_layer5_definition(
                        "guard_profile", edit["payload"], str(edit["object_id"])
                    )
                    for edit in layer5_edits
                    if edit.get("object_kind") == "guard_profile"
                    and edit.get("operation") == "replace"
                },
            ),
        )
    newly_invalidated = frozenset(
        ("layer5:" + entry.consumer_id)
        for entry in impact_entries
        if entry.layer == "layer5" and entry.classification == "breaking"
    )
    invalidated = newly_invalidated | (
        previous_invalidated
        - frozenset(
            "layer5:" + reaction_id for reaction_id in replaced_reaction_ids | removed_reaction_ids
        )
    )
    if stored_layer5 is None:
        layer5 = stage_routine_reactions(
            layer5_edits, registry, semantic, labels, capability_results
        ).record
    elif invalidated:
        invalidated_consumers = layer5_invalidations(invalidated)
        layer5 = restage_routine_reactions_with_invalidated(
            stored_layer5,
            registry,
            semantic,
            labels,
            layer5_edits,
            replaced_reaction_ids,
            removed_reaction_ids,
            renamed_reaction_ids,
            invalidated_consumers.reactions,
            invalidated_consumers.guard_profiles,
            readded_reaction_ids,
            roots.reactions,
            capability_results,
        ).record
    else:
        layer5 = restage_routine_reactions(
            stored_layer5,
            registry,
            semantic,
            labels,
            layer5_edits,
            replaced_reaction_ids,
            removed_reaction_ids,
            renamed_reaction_ids,
            readded_reaction_ids,
            roots.reactions,
            capability_results,
        ).record
    layer6_generation, layer6, _ = stage_layer6_recipients(
        frozenset(registry.persons.by_person_id),
        stored=stored_layer6 or (active.records[4] if active is not None else None),
        edits=layer6_edits,
        notify_services=notify_services,
        bootstrap=bootstrap_layer6,
    )
    records = (layer2, layer3, layer4, layer5, layer6)
    refs = tuple(record.ref for record in records)
    base = (
        manifest.previous_composed_generation_id
        if manifest is not None
        else base_composed_generation_id
    )
    impact = stage_composed_impact(base, refs, impact_entries)
    if stored_impact is not None:
        if manifest is None or stored_impact != stage_composed_impact(
            stored_impact.base_composed_generation_id,
            stored_impact.candidate_layers,
            stored_impact.entries,
        ):
            raise ValueError("Stored impact record is not canonical")
        impact = stored_impact
    composed_id = "composed-" + sha256(canonical_json_bytes(refs)).hexdigest()
    if manifest is None:
        manifest = ComposedGenerationManifest(
            composed_id,
            base,
            refs,
            impact.fingerprint,
            tuple(sorted(newly_invalidated)),
            "heima.preview",
            format_instant(datetime.now(UTC)),
        )
    elif (
        manifest.layers != refs
        or manifest.impact_fingerprint != impact.fingerprint
        or (
            active is not None
            and manifest.invalidated_dependents != tuple(sorted(newly_invalidated))
        )
    ):
        raise ValueError("Commit manifest differs from composed preview")
    staged_semantic = stage_semantic_state_generation(
        registry,
        semantic,
        manifest,
        reaction_decision_claims(
            layer5,
            layer5_invalidations(invalidated).reactions,
        ),
    )
    core = tuple(
        FixedStateProducerRegistration(
            StaticStateClaim(record.claim[0], record.claim[1], "layer2.registry"),
            FactSourceFingerprint(
                "system",
                record.core_producer_id,
                None,
                "heima",
                record.signature.execution_fingerprint,
                None,
            ),
        )
        for record in registry.core_household_records
    )
    fixed = (
        *core,
        *layer2_sensor_registrations(registry),
        *layer2_actuator_channel_registrations(registry),
    )
    producers = assemble_composed_semantic_state_generation(
        staged_semantic, fixed, layer2_variable=layer2_fusion_registrations(registry)
    )
    return ChangeSetPreview(
        registry,
        semantic,
        records,
        layer6_generation,
        impact,
        producers,
        labels,
        layer5_edits,
        layer6_edits,
        notify_services,
        replaced_reaction_ids,
        replaced_guard_profile_ids,
        readded_reaction_ids,
        readded_guard_profile_ids,
        roots,
        removed_reaction_ids,
        renamed_reaction_ids,
        invalidated,
        _overlap_warnings(layer5, layer5_edits)
        + tuple(
            StagingWarning(
                diagnostic.owner_layer,
                diagnostic.object_kind,
                diagnostic.object_id,
                diagnostic.field_path,
                diagnostic.code,
                diagnostic.params,
            )
            for diagnostic in registry.rooms.diagnostics
        ),
    )
