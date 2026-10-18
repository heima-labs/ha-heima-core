"""Isolated live probe of Heima's HA State registry adapter."""

import logging

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass, config):
    hass.states.async_set("sensor.heima_v3_lab_source", "ready", {"value": "ok"})
    reader = HABindingReader(hass.states, lambda _sensor, raw: raw in ("ready", "ok"))
    state = StagedSensorRead("lab-state", StateReadBinding("sensor.heima_v3_lab_source"))
    attribute = StagedSensorRead(
        "lab-attribute", AttributeReadBinding("sensor.heima_v3_lab_source", "value")
    )
    missing = StagedSensorRead("lab-missing", StateReadBinding("sensor.heima_v3_missing"))
    if not (reader.read_sensor(state) and reader.read_sensor(attribute)):
        raise RuntimeError("HA State adapter failed to read real state and attribute")
    if reader.read_sensor(missing):
        raise RuntimeError("HA State adapter treated an absent entity as available")
    _LOGGER.warning("HEIMA_V3_LAB_BINDING_READER_PASS real_state_attribute_missing")
    return True
