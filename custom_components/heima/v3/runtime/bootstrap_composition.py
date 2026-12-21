"""Bootstrap stored composition against current core staging."""

import logging
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import ComposedGenerationManifest, LayerGenerationRef
from ..contracts.instants import format_instant
from ..storage.decode_layer2_context import decode_layer2_context_definitions
from ..storage.drop_layer2_archive_object import drop_layer2_archive_object
from ..storage.empty_layer_generation import restage_empty_layer_generation
from ..storage.layer2_definition_archive import Layer2DefinitionArchive
from ..storage.migrate_legacy_room_archive import migrate_legacy_room_archive
from ..storage.read_composed_generation import UnvalidatedComposition
from ..storage.restage_supported_layer2_archive import stage_supported_layer2_archive
from .actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from .bootstrap_composed_impact import classify_bootstrap_impacts
from .bootstrap_reaction_restage import classify_stored_reactions
from .change_set_preview import (
    CORE_OCCUPANCY_VERSIONS,
    core_occupancy_definitions,
    stage_change_set_preview,
)
from .composed_impact import ComposedImpactEntry
from .core_formula_bootstrap import build_core_formula_registry
from .layer6_recipient_staging import recipient_definitions
from .numeric_interpretation import CoreUnitConversionRegistry
from .registry_candidate import RegistryCandidate, RegistryHASnapshot
from .semantic_static_candidate import stage_semantic_static_candidate
from .staging_error import StagingFailure
from .startup_runtime import StartupRuntimeCore

_LOGGER = logging.getLogger(__name__)


async def restage_bootstrap_composition(
    runtime: StartupRuntimeCore,
    stored: UnvalidatedComposition,
    archive: Layer2DefinitionArchive,
    snapshot: RegistryHASnapshot,
    unit_registry: CoreUnitConversionRegistry,
    labels: Mapping[str, Mapping[str, str]],
    stage_layer2: Callable[..., RegistryCandidate] = stage_supported_layer2_archive,
) -> None:
    """Stage the stored image and publish a verified or system-upgraded image."""
    rejected: list[tuple[str, str, str]] = []
    live_person_ids = frozenset(source.ha_person_id for source in snapshot.person_sources)
    for person in decode_layer2_context_definitions(archive).persons:
        person_id = person.ha_person_id
        if person_id not in live_person_ids:
            _LOGGER.warning("Heima V3 Person diagnostics: ha_person_absent %s", person_id)
        if (
            person_id in snapshot.person_user_links
            and snapshot.person_user_links[person_id] != person.ha_user_id
        ):
            _LOGGER.warning("Heima V3 Person diagnostics: ha_user_link_changed %s", person_id)
        if person.ha_user_id is not None and person.ha_user_id not in snapshot.user_ids:
            _LOGGER.warning("Heima V3 Person diagnostics: ha_user_absent %s", person_id)
    working_archive, missing_area_objects = migrate_legacy_room_archive(archive)
    rejected.extend(
        (kind, object_id, "unknown_reference") for kind, object_id in missing_area_objects
    )
    while True:
        try:
            registry = stage_layer2(
                working_archive,
                snapshot,
                core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
                unit_registry=unit_registry,
                formulas=build_core_formula_registry(),
            )
            break
        except StagingFailure as failure:
            if (
                failure.owner_layer != "layer2"
                or failure.object_kind is None
                or failure.object_id is None
            ):
                raise
            working_archive = drop_layer2_archive_object(
                working_archive, failure.object_kind, failure.object_id
            )
            rejected.append((failure.object_kind, failure.object_id, failure.code))
    if registry.definition_fingerprint != stored.layers[0].ref.definition_fingerprint:
        working_archive = replace(
            working_archive,
            ref=LayerGenerationRef(
                "layer2",
                "layer2-" + registry.definition_fingerprint,
                registry.definition_fingerprint,
            ),
        )
        registry = stage_layer2(
            working_archive,
            snapshot,
            core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
            unit_registry=unit_registry,
            formulas=build_core_formula_registry(),
        )
    for diagnostic in registry.rooms.diagnostics:
        _LOGGER.warning(
            "Heima V3 Room answer diagnostics: %s %s %s",
            diagnostic.code,
            diagnostic.object_id,
            diagnostic.field_path,
        )
    for index in (1,):
        restage_empty_layer_generation(stored.layers[index])
    semantic = stage_semantic_static_candidate(
        registry,
        core_occupancy_definitions(registry),
        core_versions=CORE_OCCUPANCY_VERSIONS,
        indirect_contracts=(),
    )
    impacts = classify_bootstrap_impacts(
        archive,
        stored.layers[2],
        stored.layers[3],
        registry,
        semantic,
        current_invalidated=runtime.current_invalidated,
    )
    roots = await runtime.retained_reaction_roots()
    reaction_restage = classify_stored_reactions(
        stored.layers[3],
        registry,
        semantic,
        labels,
        generation_ids=roots.reactions,
        invalidated=runtime.current_invalidated
        | frozenset(
            "layer5:" + entry.consumer_id
            for entry in impacts
            if entry.layer == "layer5" and entry.classification == "breaking"
        ),
    )
    impacts = (
        *impacts,
        *(
            ComposedImpactEntry("layer5", reaction_id, "breaking", "configuration_invalid")
            for reaction_id, _ in reaction_restage.rejected
            if not any(
                entry.layer == "layer5"
                and entry.consumer_id == reaction_id
                and entry.classification == "breaking"
                for entry in impacts
            )
        ),
    )
    preview = stage_change_set_preview(
        registry,
        base_composed_generation_id=stored.manifest.composed_generation_id,
        stored_layer5=reaction_restage.layer5,
        stored_layer6=stored.layers[4],
        bootstrap_layer6=True,
        labels=labels,
        current_invalidated=runtime.current_invalidated,
        bootstrap_impact_entries=impacts,
    )
    unchanged = (
        not rejected
        and not reaction_restage.rejected
        and not reaction_restage.mismatched
        and all(
            record.ref == layer.ref and record.definition_bytes == layer.definition_bytes
            for record, layer in zip(preview.records, stored.layers)
        )
    )
    layer4_generation_id = None
    if (
        preview.records[2].ref == stored.layers[2].ref
        and preview.records[2].definition_bytes != stored.layers[2].definition_bytes
    ):
        layer4_generation_id = "layer4-" + sha256(preview.records[2].definition_bytes).hexdigest()
        preview = stage_change_set_preview(
            registry,
            base_composed_generation_id=stored.manifest.composed_generation_id,
            stored_layer5=reaction_restage.layer5,
            stored_layer6=stored.layers[4],
            bootstrap_layer6=True,
            labels=labels,
            current_invalidated=runtime.current_invalidated,
            bootstrap_impact_entries=impacts,
            bootstrap_layer4_generation_id=layer4_generation_id,
        )
    for recipient in recipient_definitions(stored.layers[4]):
        if (
            recipient.ha_person_id is not None
            and recipient.ha_person_id not in registry.persons.by_person_id
        ):
            _LOGGER.warning(
                "Bootstrap kept layer6 recipient %s: unknown_reference",
                recipient.recipient_id,
            )
    if unchanged:
        installed = stage_change_set_preview(
            registry,
            manifest=stored.manifest,
            stored_impact=stored.impact,
            stored_layer5=reaction_restage.layer5,
            stored_layer6=stored.layers[4],
            bootstrap_layer6=True,
            labels=labels,
            current_invalidated=runtime.current_invalidated,
        )
        await runtime.reload_reaction_authorities()
        runtime.install_restaged_composition(installed)
        return
    invalidated = tuple(
        sorted(
            [f"layer2:{kind}:{object_id}" for kind, object_id, _ in rejected]
            + [
                f"{entry.layer}:{entry.consumer_id}"
                for entry in impacts
                if entry.classification == "breaking"
            ]
        )
    )
    operation_id = (
        "bootstrap-"
        + sha256(
            canonical_json_bytes(
                (
                    stored.manifest.composed_generation_id,
                    tuple(record.ref for record in preview.records),
                )
            )
        ).hexdigest()
    )
    manifest = ComposedGenerationManifest(
        "composed-" + sha256(canonical_json_bytes(operation_id)).hexdigest(),
        stored.manifest.composed_generation_id,
        tuple(record.ref for record in preview.records),
        preview.impact.fingerprint,
        invalidated,
        "system",
        format_instant(datetime.now(UTC)),
    )
    committed = stage_change_set_preview(
        registry,
        manifest=manifest,
        stored_layer5=reaction_restage.layer5,
        stored_layer6=stored.layers[4],
        bootstrap_layer6=True,
        labels=labels,
        current_invalidated=runtime.current_invalidated,
        bootstrap_impact_entries=impacts,
        bootstrap_layer4_generation_id=layer4_generation_id,
    )
    for kind, object_id, code in rejected:
        _LOGGER.warning("Bootstrap invalidated layer2 %s %s: %s", kind, object_id, code)
    for entry in impacts:
        if entry.classification == "breaking" and entry.consumer_id not in {
            reaction_id for reaction_id, _ in reaction_restage.rejected
        }:
            _LOGGER.warning(
                "Bootstrap invalidated %s consumer %s: configuration_invalid",
                entry.layer,
                entry.consumer_id,
            )
    for reaction_id, code in reaction_restage.rejected:
        _LOGGER.warning("Bootstrap invalidated layer5 Reaction %s: %s", reaction_id, code)
    for reaction_id, generation_id in reaction_restage.mismatched:
        _LOGGER.warning(
            "Bootstrap excluded mismatched Reaction %s generation %s",
            reaction_id,
            generation_id,
        )
    if reaction_restage.mismatched:
        await runtime.reload_reaction_authorities()
        runtime.publish_bootstrap_in_memory(committed, reaction_restage.mismatched)
        return
    await runtime.commit_bootstrap_upgrade(committed)
