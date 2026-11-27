"""B1 current HA state extraction into one staged Sensor assessment."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.binding_reader import RawBindingInput
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import CalendarWindow, Window
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.sensor_input_staging import calendar as _calendar
from tests.v3.support.sensor_staging import mapped as _mapped
from tests.v3.support.sensor_staging import numeric as _numeric

NOW = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)


@dataclass(frozen=True)
class State:
    state: str
    attributes: dict[str, object]
    last_reported: datetime


class States:
    def __init__(self, by_id):
        self.by_id = by_id
        self.calls = []

    def get(self, entity_id):
        self.calls.append(entity_id)
        return self.by_id.get(entity_id)


def mapped():
    return SensorDefinition(_mapped("binary", "binary_sensor.window"), Location("casa"), "lab.open")


def numeric():
    return SensorDefinition(
        _numeric(),
        Location("casa"),
        "lab.temperature",
        max_source_age=Window(30),
        numeric_bounds=(10, 30),
    )


def test_state_binding_uses_current_ha_report_and_metadata():
    states = States({"sensor.temperature": State("20", {"unit_of_measurement": "°C"}, NOW)})
    reader = HASensorReader(states)
    result = reader.assess(numeric(), format_instant(NOW))
    assert result.available and result.value == 20 and result.confidence == 1.0
    assert states.calls == ["sensor.temperature"]
    states.by_id["sensor.temperature"] = State(
        "20", {"unit_of_measurement": "°C"}, NOW - timedelta(seconds=31)
    )
    assert not reader.assess(numeric(), format_instant(NOW)).available
    assert states.calls == ["sensor.temperature", "sensor.temperature"]


def test_state_binding_normalizes_str_enum_ha_unit_before_assessment():
    class TemperatureUnit(StrEnum):
        CELSIUS = "°C"

    states = States(
        {"sensor.temperature": State("20", {"unit_of_measurement": TemperatureUnit.CELSIUS}, NOW)}
    )
    result = HASensorReader(states).assess(numeric(), format_instant(NOW))
    assert result.available and result.value == 20
    assert result.diagnostics == ()


@pytest.mark.parametrize("state", (None, "unknown", "unavailable"))
def test_missing_or_unreadable_state_never_interprets(state):
    states = States({} if state is None else {"binary_sensor.window": State(state, {}, NOW)})
    result = HASensorReader(states).assess(mapped(), format_instant(NOW))
    assert (result.available, result.confidence, result.diagnostics) == (False, None, ())


def test_attribute_binding_distinguishes_present_null_from_missing():
    sensor_input = stage_sensor_input(
        StagedSensorRead("mode", AttributeReadBinding("climate.room", "mode")),
        _mapped().interpretation,
    )
    sensor = SensorDefinition(sensor_input, Location("casa"), "lab.mode")
    states = States({"climate.room": State("heat", {"mode": None}, NOW)})
    reader = HASensorReader(states)
    assert reader.assess(sensor, format_instant(NOW)).diagnostics == ("invalid_raw_type",)
    states.by_id["climate.room"] = State("heat", {}, NOW)
    assert reader.assess(sensor, format_instant(NOW)).diagnostics == ()


def test_calendar_uses_only_ready_active_now_view():
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("holiday", CalendarWindowReadBinding("calendar.home")), _calendar()
        ),
        Location("casa"),
        "lab.holiday",
    )
    states = States({})
    with pytest.raises(RuntimeError, match="active_now"):
        HASensorReader(states).assess(sensor, format_instant(NOW))
    reader = HASensorReader(states, calendar_active_now=lambda _: RawBindingInput(()))
    assert not reader.assess(sensor, format_instant(NOW)).available
    active = CalendarWindow(
        EvidenceInstant("2026-10-23T11:00:00.000000+00:00"),
        EvidenceInstant("2026-10-23T13:00:00.000000+00:00"),
        "holiday lunch",
        "calendar.home",
    )
    reader = HASensorReader(states, calendar_active_now=lambda _: RawBindingInput((active,)))
    assert reader.assess(sensor, format_instant(NOW)).value == "holiday"
    assert states.calls == []


@settings(max_examples=20)
@given(st.text(alphabet="0123456789", min_size=1, max_size=2))
def test_property_each_read_uses_current_state_without_cached_value(value):
    states = States({"sensor.temperature": State(value, {"unit_of_measurement": "°C"}, NOW)})
    reader = HASensorReader(states)
    first = reader.assess(numeric(), format_instant(NOW))
    states.by_id["sensor.temperature"] = State("20", {"unit_of_measurement": "°C"}, NOW)
    second = reader.assess(numeric(), format_instant(NOW))
    assert second.available and second.value == 20.0
    assert len(states.calls) == 2
    if first.available:
        assert first.value == float(value)
