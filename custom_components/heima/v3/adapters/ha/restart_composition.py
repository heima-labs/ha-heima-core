"""Restage a stored I1 composition against current HA and core contracts."""

from importlib import import_module
from typing import Protocol

from ...runtime.core_formula_bootstrap import build_core_formula_registry
from ...runtime.numeric_interpretation import build_core_unit_conversion_registry
from ...runtime.registry_candidate import RegistryHASnapshot
from ...storage.decode_layer2_actuator import decode_layer2_actuator_definitions
from ...storage.decode_layer2_sensor_inventory import decode_layer2_sensor_inventory
from ...storage.empty_layer_generation import restage_empty_layer_generation
from ...storage.layer2_definition_archive import read_layer2_definition_archive
from ...storage.restage_layer2_layer4_pair import restage_layer2_layer4_pair
from .binding_reader import HAStateRegistry
from .first_start_change_set import FIRST_START_CORE_CHANNEL_BINDINGS
from .first_start_preview import stage_first_start_preview
from .sensor_unit_snapshot import snapshot_quantitative_state_units
from .startup import HAStartupRuntime


class _Hass(Protocol):
    states: HAStateRegistry


def restage_first_start_composition(hass: _Hass, runtime: HAStartupRuntime) -> None:
    """Install only after every archived layer matches a freshly staged image."""
    stored = runtime.stored_composition
    if stored is None:
        return
    if tuple(layer.ref for layer in stored.layers) != stored.manifest.layers:
        raise ValueError("Stored layer order differs from composed manifest")
    archive = read_layer2_definition_archive(stored.layers[0])
    unit_registry = build_core_unit_conversion_registry(frozenset(), ())
    sensors = decode_layer2_sensor_inventory(
        archive, unit_registry=unit_registry, staged_source_units={}
    ).sensors
    actuators = decode_layer2_actuator_definitions(archive).actuators
    area_registry = import_module("homeassistant.helpers.area_registry")
    areas = area_registry.async_get(hass).areas
    entity_names: dict[str, str] = {}
    for actuator in actuators:
        state = hass.states.get(actuator.entity_id)
        if state is None:
            continue
        name = state.attributes.get("friendly_name")
        entity_names[actuator.entity_id] = name if type(name) is str else actuator.entity_id
    snapshot = RegistryHASnapshot(
        {area_id: area.name for area_id, area in areas.items()},
        (),
        frozenset(),
        frozenset(),
        entity_names,
        snapshot_quantitative_state_units(hass.states, sensors),
    )
    pair = restage_layer2_layer4_pair(
        stored.layers[0],
        stored.layers[2],
        snapshot,
        core_channel_bindings=FIRST_START_CORE_CHANNEL_BINDINGS,
        core_versions={},
        indirect_contracts=(),
        unit_registry=unit_registry,
        formulas=build_core_formula_registry(),
    )
    for index in (1, 3, 4):
        restage_empty_layer_generation(stored.layers[index])
    if pair.layer4.changed_resolver_ids:
        raise ValueError("Stored semantic implementation changed before activation")
    preview = stage_first_start_preview(pair.layer2, manifest=stored.manifest)
    if preview.semantic.generation_fingerprint != pair.layer4.candidate.generation_fingerprint:
        raise ValueError("Restaged semantic candidate differs from stored generation")
    if any(
        record.ref != layer.ref or record.definition_bytes != layer.definition_bytes
        for record, layer in zip(preview.records, stored.layers, strict=True)
    ):
        raise ValueError("Restaged definition differs from stored layer archive")
    runtime.install_restaged_composition(preview)
