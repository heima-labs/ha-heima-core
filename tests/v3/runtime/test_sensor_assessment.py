"""Layer-2 Sensor availability gates over one already extracted HA input."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    RegisteredUnitConversion,
    UnitConversionRef,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_assessment import assess_sensor_reading
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.sensor_staging import mapped as _mapped
from tests.v3.support.sensor_staging import numeric as _numeric

NOW = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)


def mapped(**changes):
    return replace(
        SensorDefinition(_mapped(), Location("casa"), "lab.state", reliability=0.7), **changes
    )


def numeric(**changes):
    return replace(SensorDefinition(_numeric(), Location("casa"), "lab.temperature"), **changes)


def read(sensor, *, present=True, raw="on", reported=NOW, unit=None, device=None, state=None):
    return assess_sensor_reading(
        sensor,
        raw_available=present,
        raw=raw,
        observed_at=format_instant(NOW),
        last_reported=reported,
        live_unit=unit,
        live_device_class=device,
        live_state_class=state,
    )


def test_missing_input_skips_interpretation_and_reports_unavailable():
    result = read(mapped(), present=False, raw=object())
    assert (result.available, result.value, result.confidence, result.diagnostics) == (
        False,
        None,
        None,
        (),
    )


def test_mapping_value_is_the_fact_value_without_a_preparation_envelope():
    result = read(mapped())
    assert result.available and result.value is True


@pytest.mark.parametrize(
    ("reported", "available"),
    [
        (NOW - timedelta(seconds=10, microseconds=1), False),
        (NOW - timedelta(seconds=10), True),
        (NOW, True),
        (NOW + timedelta(microseconds=1), False),
        (None, False),
        (NOW.replace(tzinfo=None), False),
    ],
)
def test_report_age_uses_last_reported_inclusive_boundary(reported, available):
    result = read(mapped(max_source_age=Window(10)), reported=reported)
    assert result.available is available
    assert result.confidence == (0.7 if available else None)
    assert ("source_age_invalid" in result.diagnostics) is (not available)


def test_large_valid_source_age_has_no_timedelta_overflow():
    result = read(mapped(max_source_age=Window(1e20)), reported=NOW - timedelta(days=1))
    assert result.available and result.confidence == 0.7


@pytest.mark.parametrize(
    ("raw", "available"),
    [("9.999", False), ("10", True), ("20", True), ("20.001", False)],
)
def test_numeric_bounds_apply_after_canonical_conversion(raw, available):
    result = read(numeric(numeric_bounds=(10, 20)), raw=raw, unit="°C")
    assert result.available is available
    assert ("numeric_out_of_bounds" in result.diagnostics) is (not available)


def test_numeric_bound_uses_converted_value_and_rejects_wrong_live_unit():
    ref = UnitConversionRef("fahrenheit_to_celsius", "1")
    registry = build_core_unit_conversion_registry(
        frozenset(("°F", "°C")),
        (RegisteredUnitConversion(ref, "°F", "°C", lambda value: (value - 32) * 5 / 9),),
    )
    contract = stage_quantitative_unit_contract(
        source_unit="°F",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=ref,
        registry=registry,
    )
    sensor_input = stage_sensor_input(
        StagedSensorRead("temperature", StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=contract,
        expected_unit="°F",
        staged_source_unit="°F",
    )
    sensor = SensorDefinition(
        sensor_input, Location("casa"), "lab.temperature", numeric_bounds=(19, 21)
    )
    result = read(sensor, raw="68", unit="°F")
    assert result.available and result.value == pytest.approx(20)
    assert not read(sensor, raw="68", unit="°C").available


def test_quantitative_unit_drift_blocks_while_class_drift_only_diagnoses():
    sensor = numeric(expected_device_class="temperature", expected_state_class="measurement")
    changed_classes = read(sensor, raw="19", unit="°C", device="humidity", state="total")
    assert changed_classes.available is True
    assert changed_classes.diagnostics == ("device_class_drift", "state_class_drift")
    changed_unit = read(sensor, raw="19", unit="°F", device="humidity", state="total")
    assert changed_unit.available is False and changed_unit.confidence is None
    assert "source_unit_drift" in changed_unit.diagnostics


@settings(max_examples=30)
@given(st.floats(min_value=0, max_value=20, allow_nan=False, allow_infinity=False))
def test_property_available_numeric_values_respect_inclusive_bounds(value):
    result = read(numeric(numeric_bounds=(5, 15)), raw=str(value), unit="°C")
    if result.available:
        assert 5 <= result.value <= 15
        assert result.confidence == 1.0
    else:
        assert result.confidence is None
