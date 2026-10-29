"""Freeze the HA inputs needed by Layer-2 change-set staging."""

from importlib import import_module
from typing import Protocol

from ...runtime.actuator_staging import ActuatorDefinition
from ...runtime.registry_candidate import RegistryHASnapshot
from ...runtime.sensor_staging import SensorDefinition
from .binding_reader import HAStateRegistry
from .sensor_unit_snapshot import snapshot_quantitative_state_units


class _Hass(Protocol):
    states: HAStateRegistry


def snapshot_registry_ha(
    hass: _Hass,
    *,
    sensors: tuple[SensorDefinition, ...],
    actuators: tuple[ActuatorDefinition, ...],
) -> RegistryHASnapshot:
    """Read HA area names and referenced entity metadata once per staging pass."""
    area_registry = import_module("homeassistant.helpers.area_registry")
    areas = area_registry.async_get(hass).areas
    entity_names: dict[str, str] = {}
    for actuator in actuators:
        state = hass.states.get(actuator.entity_id)
        if state is None:
            continue
        name = state.attributes.get("friendly_name")
        entity_names[actuator.entity_id] = name if type(name) is str else actuator.entity_id
    return RegistryHASnapshot(
        {area_id: area.name for area_id, area in areas.items()},
        (),
        frozenset(),
        frozenset(),
        entity_names,
        snapshot_quantitative_state_units(hass.states, sensors),
    )
