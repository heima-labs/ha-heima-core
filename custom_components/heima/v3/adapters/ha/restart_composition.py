"""Restage a stored composition against current HA and core contracts."""

import logging
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Protocol

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.generations import ComposedGenerationManifest, LayerGenerationRef
from ...contracts.instants import format_instant
from ...runtime.actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from ...runtime.bootstrap_composed_impact import classify_bootstrap_impacts
from ...runtime.change_set_preview import (
    CORE_OCCUPANCY_VERSIONS,
    core_occupancy_definitions,
    stage_change_set_preview,
)
from ...runtime.core_formula_bootstrap import (
    build_core_formula_registry,
    build_initial_core_unit_registry,
)
from ...runtime.semantic_static_candidate import stage_semantic_static_candidate
from ...runtime.staging_error import StagingFailure
from ...storage.decode_layer2_actuator import decode_layer2_actuator_definitions
from ...storage.decode_layer2_context import decode_layer2_context_definitions
from ...storage.decode_layer2_sensor_inventory import (
    archived_state_source_units,
    decode_layer2_sensor_inventory,
)
from ...storage.drop_layer2_archive_object import drop_layer2_archive_object
from ...storage.empty_layer_generation import restage_empty_layer_generation
from ...storage.layer2_definition_archive import read_layer2_definition_archive
from ...storage.restage_supported_layer2_archive import stage_supported_layer2_archive
from .binding_reader import HAStateRegistry
from .change_set_snapshot import snapshot_registry_ha, snapshot_registry_ha_with_persons
from .reaction_resources import reaction_descriptor_labels
from .startup import HAStartupRuntime


class _Hass(Protocol):
    states: HAStateRegistry


_LOGGER = logging.getLogger(__name__)


async def restage_first_start_composition(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Install an identical image or commit one code-upgrade successor."""
    stored = runtime.stored_composition
    if stored is None:
        return
    if tuple(layer.ref for layer in stored.layers) != stored.manifest.layers:
        raise ValueError("Stored layer order differs from composed manifest")
    archive = read_layer2_definition_archive(stored.layers[0])
    unit_registry = build_initial_core_unit_registry()
    sensors = decode_layer2_sensor_inventory(
        archive,
        unit_registry=unit_registry,
        staged_source_units=archived_state_source_units(archive),
    ).sensors
    actuators = decode_layer2_actuator_definitions(archive).actuators
    persons = decode_layer2_context_definitions(archive).persons
    snapshot = (
        await snapshot_registry_ha_with_persons(
            hass, sensors=sensors, actuators=actuators, persons=persons
        )
        if persons
        else snapshot_registry_ha(hass, sensors=sensors, actuators=actuators)
    )
    rejected: list[tuple[str, str, str]] = []
    working_archive = archive
    while True:
        try:
            registry = stage_supported_layer2_archive(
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
        registry = stage_supported_layer2_archive(
            working_archive,
            snapshot,
            core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
            unit_registry=unit_registry,
            formulas=build_core_formula_registry(),
        )
    for index in (1, 4):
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
    preview = stage_change_set_preview(
        registry,
        base_composed_generation_id=stored.manifest.composed_generation_id,
        stored_layer5=stored.layers[3],
        labels=reaction_descriptor_labels(),
        current_invalidated=runtime.current_invalidated,
        bootstrap_impact_entries=impacts,
    )
    unchanged = not rejected and all(
        record.ref == layer.ref and record.definition_bytes == layer.definition_bytes
        for record, layer in zip(preview.records, stored.layers)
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
            stored_layer5=stored.layers[3],
            labels=reaction_descriptor_labels(),
            current_invalidated=runtime.current_invalidated,
            bootstrap_impact_entries=impacts,
            bootstrap_layer4_generation_id=layer4_generation_id,
        )
    if unchanged:
        installed = stage_change_set_preview(
            registry,
            manifest=stored.manifest,
            stored_impact=stored.impact,
            stored_layer5=stored.layers[3],
            labels=reaction_descriptor_labels(),
            current_invalidated=runtime.current_invalidated,
        )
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
        stored_layer5=stored.layers[3],
        labels=reaction_descriptor_labels(),
        current_invalidated=runtime.current_invalidated,
        bootstrap_impact_entries=impacts,
        bootstrap_layer4_generation_id=layer4_generation_id,
    )
    for kind, object_id, code in rejected:
        _LOGGER.warning("Bootstrap invalidated layer2 %s %s: %s", kind, object_id, code)
    for entry in impacts:
        if entry.classification == "breaking":
            _LOGGER.warning(
                "Bootstrap invalidated %s consumer %s: configuration_invalid",
                entry.layer,
                entry.consumer_id,
            )
    await runtime.commit_bootstrap_upgrade(committed)
