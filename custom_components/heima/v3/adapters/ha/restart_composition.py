"""Restage a stored I1 composition against current HA and core contracts."""

from typing import Protocol

from ...runtime.actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from ...runtime.change_set_preview import (
    CORE_OCCUPANCY_VERSIONS,
    stage_change_set_preview,
)
from ...runtime.core_formula_bootstrap import (
    build_core_formula_registry,
    build_initial_core_unit_registry,
)
from ...storage.decode_layer2_actuator import decode_layer2_actuator_definitions
from ...storage.decode_layer2_context import decode_layer2_context_definitions
from ...storage.decode_layer2_sensor_inventory import (
    archived_state_source_units,
    decode_layer2_sensor_inventory,
)
from ...storage.empty_layer_generation import restage_empty_layer_generation
from ...storage.layer2_definition_archive import read_layer2_definition_archive
from ...storage.restage_layer2_layer4_pair import restage_layer2_layer4_pair
from .binding_reader import HAStateRegistry
from .change_set_snapshot import snapshot_registry_ha, snapshot_registry_ha_with_persons
from .reaction_resources import reaction_descriptor_labels
from .startup import HAStartupRuntime


class _Hass(Protocol):
    states: HAStateRegistry


async def restage_first_start_composition(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Install only after every archived layer matches a freshly staged image."""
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
    pair = restage_layer2_layer4_pair(
        stored.layers[0],
        stored.layers[2],
        snapshot,
        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
        core_versions=CORE_OCCUPANCY_VERSIONS,
        indirect_contracts=(),
        unit_registry=unit_registry,
        formulas=build_core_formula_registry(),
    )
    for index in (1, 4):
        restage_empty_layer_generation(stored.layers[index])
    if pair.layer4.changed_resolver_ids:
        raise ValueError("Stored semantic implementation changed before activation")
    preview = stage_change_set_preview(
        pair.layer2,
        manifest=stored.manifest,
        stored_impact=stored.impact,
        stored_layer5=stored.layers[3],
        labels=reaction_descriptor_labels(),
        current_invalidated=runtime.current_invalidated,
    )
    if preview.semantic.generation_fingerprint != pair.layer4.candidate.generation_fingerprint:
        raise ValueError("Restaged semantic candidate differs from stored generation")
    if any(
        record.ref != layer.ref or record.definition_bytes != layer.definition_bytes
        for record, layer in zip(preview.records, stored.layers, strict=True)
    ):
        raise ValueError("Restaged definition differs from stored layer archive")
    runtime.install_restaged_composition(preview)
