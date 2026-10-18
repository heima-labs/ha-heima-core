"""Isolated live probe of Heima's HA State registry adapter."""

import logging

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input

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
    hass.states.async_set("sensor.heima_v3_lab_temperature", "20.5", {"unit_of_measurement": "°C"})
    numeric_read = StagedSensorRead(
        "lab-temperature", StateReadBinding("sensor.heima_v3_lab_temperature")
    )
    staged_state = hass.states.get("sensor.heima_v3_lab_temperature")
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    unit = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    staged = stage_sensor_input(
        numeric_read,
        NumericInterpretation(),
        unit_contract=unit,
        expected_unit="°C",
        staged_source_unit=staged_state.attributes.get("unit_of_measurement"),
    )
    decoded = []
    numeric_reader = HABindingReader(
        hass.states,
        lambda _sensor, raw: decoded.append(staged.decode(raw)) or decoded[-1].available,
        check_state_source=lambda _sensor, state: staged.check_live_source_unit(
            state.attributes.get("unit_of_measurement")
        ),
    )
    if not numeric_reader.read_sensor(numeric_read) or decoded[-1].value != 20.5:
        raise RuntimeError("HA numeric Sensor did not decode its registered unit")
    hass.states.async_set("sensor.heima_v3_lab_temperature", "68", {"unit_of_measurement": "°F"})
    if numeric_reader.read_sensor(numeric_read) or len(decoded) != 1:
        raise RuntimeError("HA numeric Sensor accepted source-unit drift")
    _LOGGER.warning("HEIMA_V3_LAB_BINDING_READER_PASS real_state_attribute_missing")
    _LOGGER.warning("HEIMA_V3_LAB_NUMERIC_UNIT_GATE_PASS")
    return True
