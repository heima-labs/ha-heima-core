"""Collect current HA state-unit metadata for Layer-2 candidate staging."""

from collections.abc import Mapping
from types import MappingProxyType

from ...runtime.read_binding_inventory import StateReadBinding
from ...runtime.sensor_staging import SensorDefinition
from .binding_reader import HAStateRegistry


def plain_ha_unit(value: object) -> object:
    """Convert HA string-like unit values to plain domain strings."""
    return str(value) if isinstance(value, str) else value


def snapshot_quantitative_state_units(
    states: HAStateRegistry, sensors: tuple[SensorDefinition, ...]
) -> Mapping[str, str]:
    """Read only state-authority quantitative units, once per HA entity."""
    if not callable(getattr(states, "get", None)):
        raise TypeError("Sensor unit snapshot needs HA states and concrete Sensor tuple")
    entities: set[str] = set()
    for sensor in sensors:
        unit = sensor.sensor_input.unit_contract
        if unit is None or unit.source_unit_authority != "ha_state_metadata":
            continue
        binding = sensor.sensor_input.read.binding
        if type(binding) is not StateReadBinding:
            raise ValueError("HA state unit authority needs a state binding")
        entities.add(binding.entity_id)
    result: dict[str, str] = {}
    for entity_id in sorted(entities):
        state = states.get(entity_id)
        if state is None:
            continue
        attributes = state.attributes
        if not isinstance(attributes, Mapping):
            raise TypeError("HA State.attributes must be a mapping")
        value = plain_ha_unit(attributes.get("unit_of_measurement"))
        if type(value) is str:
            result[entity_id] = value
    return MappingProxyType(result)
