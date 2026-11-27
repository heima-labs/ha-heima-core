"""Fresh HA unit metadata is a staging input for quantitative state Sensors."""

from dataclasses import dataclass
from enum import StrEnum

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.sensor_unit_snapshot import (
    snapshot_quantitative_state_units,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.sensor_staging import mapped as _mapped
from tests.v3.support.sensor_staging import numeric as _numeric


@dataclass(frozen=True)
class State:
    state: str
    attributes: object


class States:
    def __init__(self, by_id):
        self.by_id = by_id
        self.calls = []

    def get(self, entity_id):
        self.calls.append(entity_id)
        return self.by_id.get(entity_id)


def _state_sensor(sensor_id="temperature"):
    return SensorDefinition(_numeric(sensor_id), Location("casa"), f"lab.{sensor_id}")


def _attribute_sensor():
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    unit = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="declared_attribute_contract",
        conversion_ref=None,
        registry=registry,
    )
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("attribute", AttributeReadBinding("sensor.temperature", "target")),
            NumericInterpretation(),
            unit_contract=unit,
            expected_unit="°C",
        ),
        Location("casa"),
        "lab.attribute",
    )


def test_only_state_authority_quantitative_sensors_read_ha_unit_once():
    states = States({"sensor.temperature": State("unknown", {"unit_of_measurement": "°C"})})
    snapshot = snapshot_quantitative_state_units(
        states,
        (
            _state_sensor(),
            _state_sensor("second"),
            _attribute_sensor(),
            SensorDefinition(_mapped("binary"), Location("casa"), "lab.binary"),
        ),
    )
    assert snapshot == {"sensor.temperature": "°C"}
    assert states.calls == ["sensor.temperature"]
    with pytest.raises(TypeError):
        snapshot["sensor.temperature"] = "°F"


def test_str_enum_ha_unit_is_copied_as_plain_string():
    class TemperatureUnit(StrEnum):
        CELSIUS = "°C"

    states = States(
        {"sensor.temperature": State("20", {"unit_of_measurement": TemperatureUnit.CELSIUS})}
    )
    unit = snapshot_quantitative_state_units(states, (_state_sensor(),))["sensor.temperature"]
    assert unit == "°C"
    assert type(unit) is str


@pytest.mark.parametrize("unit", [None, 20, True])
def test_missing_or_nonstring_ha_unit_is_absent_for_candidate_rejection(unit):
    states = States({"sensor.temperature": State("20", {"unit_of_measurement": unit})})
    assert snapshot_quantitative_state_units(states, (_state_sensor(),)) == {}


def test_empty_ha_unit_is_copied_for_exact_candidate_mismatch():
    states = States({"sensor.temperature": State("20", {"unit_of_measurement": ""})})
    assert snapshot_quantitative_state_units(states, (_state_sensor(),)) == {
        "sensor.temperature": ""
    }


def test_missing_state_is_absent_and_malformed_attributes_reject():
    assert snapshot_quantitative_state_units(States({}), (_state_sensor(),)) == {}
    with pytest.raises(TypeError, match="attributes"):
        snapshot_quantitative_state_units(
            States({"sensor.temperature": State("20", [])}), (_state_sensor(),)
        )


def test_new_snapshot_reads_changed_metadata_and_skips_attribute_only():
    states = States({"sensor.temperature": State("20", {"unit_of_measurement": "°C"})})
    assert snapshot_quantitative_state_units(states, (_state_sensor(),)) == {
        "sensor.temperature": "°C"
    }
    states.by_id["sensor.temperature"] = State("20", {"unit_of_measurement": "°F"})
    assert snapshot_quantitative_state_units(states, (_state_sensor(),)) == {
        "sensor.temperature": "°F"
    }
    states.calls.clear()
    assert snapshot_quantitative_state_units(states, (_attribute_sensor(),)) == {}
    assert states.calls == []


@given(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ°/", min_size=1, max_size=8))
@settings(max_examples=15)
def test_property_primitive_unit_is_copied_verbatim(unit):
    states = States({"sensor.temperature": State("20", {"unit_of_measurement": unit})})
    assert (
        snapshot_quantitative_state_units(states, (_state_sensor(),))["sensor.temperature"] == unit
    )
