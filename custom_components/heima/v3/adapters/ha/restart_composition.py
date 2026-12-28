"""Read the HA snapshot for stored-composition bootstrap restaging."""

from typing import Protocol, cast

from ...runtime.actuator_staging import ActuatorDefinition
from ...runtime.bootstrap_composition import restage_bootstrap_composition
from ...runtime.core_formula_bootstrap import build_initial_core_unit_registry
from ...runtime.layer2_record import layer2_objects, read_layer2_record, stored_state_source_units
from ...runtime.person_staging import Person
from ...runtime.sensor_staging import SensorDefinition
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
    archive = read_layer2_record(stored.layers[0])
    unit_registry = build_initial_core_unit_registry()
    sensors = cast(
        tuple[SensorDefinition, ...],
        layer2_objects(archive, "sensor", staged_source_units=stored_state_source_units(archive)),
    )
    actuators = cast(tuple[ActuatorDefinition, ...], layer2_objects(archive, "actuator"))
    persons = cast(tuple[Person, ...], layer2_objects(archive, "person"))
    snapshot = (
        await snapshot_registry_ha_with_persons(
            hass,
            sensors=sensors,
            actuators=actuators,
            persons=persons,
            allow_missing=True,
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
