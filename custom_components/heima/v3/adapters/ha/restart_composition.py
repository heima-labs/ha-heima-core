"""Read the HA snapshot for stored-composition bootstrap restaging."""

from typing import Protocol

from ...runtime.bootstrap_composition import restage_bootstrap_composition
from ...runtime.core_formula_bootstrap import build_initial_core_unit_registry
from ...storage.decode_layer2_actuator import decode_layer2_actuator_definitions
from ...storage.decode_layer2_context import decode_layer2_context_definitions
from ...storage.decode_layer2_sensor_inventory import (
    archived_state_source_units,
    decode_layer2_sensor_inventory,
)
from ...storage.layer2_definition_archive import read_layer2_definition_archive
from ...storage.restage_supported_layer2_archive import stage_supported_layer2_archive
from .binding_reader import HAStateRegistry
from .change_set_snapshot import snapshot_registry_ha, snapshot_registry_ha_with_persons
from .reaction_resources import reaction_descriptor_labels
from .startup import HAStartupRuntime


class _Hass(Protocol):
    states: HAStateRegistry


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
            hass,
            sensors=sensors,
            actuators=actuators,
            persons=persons,
            allow_missing_persons=True,
        )
        if persons
        else snapshot_registry_ha(hass, sensors=sensors, actuators=actuators)
    )
    await restage_bootstrap_composition(
        runtime,
        stored,
        archive,
        snapshot,
        unit_registry,
        reaction_descriptor_labels(),
        stage_supported_layer2_archive,
    )
