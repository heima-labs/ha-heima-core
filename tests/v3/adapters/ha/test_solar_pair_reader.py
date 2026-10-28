"""One captured Sun state supplies both bounded core geometry facts."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.runtime.core_solar_sensors import (
    core_solar_sensor_definitions,
    solar_angle_conversion,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    build_core_unit_conversion_registry,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input

NOW = datetime(2026, 10, 28, 12, tzinfo=UTC)


def _sensors():
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    return core_solar_sensor_definitions(units)


class SunState:
    def __init__(self, state="above_horizon", attributes=None, reported=NOW):
        self.state = state
        self.attributes = (
            {"elevation": "45", "azimuth": "180"} if attributes is None else attributes
        )
        self.last_reported = reported


class ChangingStates:
    def __init__(self, first):
        self.first = first
        self.calls = []

    def get(self, entity_id):
        self.calls.append(entity_id)
        if len(self.calls) == 1:
            return self.first
        return SunState(attributes={"elevation": "-45", "azimuth": "0"})


def _read(state):
    states = ChangingStates(state)
    result = HASensorReader(states).assess_solar_pair(*_sensors(), format_instant(NOW))
    return result, states.calls


def test_pair_uses_one_state_snapshot_for_both_angles():
    (elevation, azimuth), calls = _read(SunState())
    assert calls == ["sun.sun"]
    assert elevation.available and azimuth.available
    assert elevation.value == pytest.approx(pi / 4)
    assert azimuth.value == pytest.approx(pi)


@pytest.mark.parametrize("state", (None, "unknown", "unavailable"))
def test_missing_or_unavailable_sun_makes_both_unavailable(state):
    source = None if state is None else SunState(state=state)
    (elevation, azimuth), calls = _read(source)
    assert calls == ["sun.sun"]
    assert not elevation.available and not azimuth.available


def test_bad_one_attribute_does_not_mask_the_other():
    (elevation, azimuth), _ = _read(SunState(attributes={"elevation": "bad", "azimuth": "180"}))
    assert not elevation.available and azimuth.available
    (elevation, azimuth), _ = _read(SunState(attributes={"elevation": "45"}))
    assert elevation.available and not azimuth.available


@pytest.mark.parametrize("age, available", [(1799, True), (1800, True), (1801, False)])
def test_both_angles_share_the_same_report_age_gate(age, available):
    (elevation, azimuth), _ = _read(SunState(reported=NOW - timedelta(seconds=age)))
    assert elevation.available is available and azimuth.available is available


def test_pair_rejects_noncore_path_before_reading_ha():
    elevation, azimuth = _sensors()
    input_ = stage_sensor_input(
        StagedSensorRead("solar_azimuth", AttributeReadBinding("sun.sun", "elevation")),
        azimuth.sensor_input.interpretation,
        unit_contract=azimuth.sensor_input.unit_contract,
    )
    states = ChangingStates(SunState())
    with pytest.raises(ValueError, match="reserved"):
        HASensorReader(states).assess_solar_pair(
            elevation, replace(azimuth, sensor_input=input_), format_instant(NOW)
        )
    assert states.calls == []


@given(
    st.floats(min_value=-90, max_value=90, allow_nan=False, allow_infinity=False),
    st.floats(min_value=0, max_value=360, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=25)
def test_property_valid_angles_from_one_snapshot_are_canonical(elevation, azimuth):
    attributes = {"elevation": elevation, "azimuth": azimuth}
    (first, second), calls = _read(SunState(attributes=attributes))
    assert calls == ["sun.sun"]
    assert first.available and second.available
    assert first.value == pytest.approx(elevation * pi / 180)
    assert second.value == pytest.approx(azimuth * pi / 180)
