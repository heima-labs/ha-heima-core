"""Reserved Sun Sensors read one HA entity with bounded canonical angles."""

from datetime import UTC, datetime, timedelta
from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_solar_sensors import (
    core_solar_sensor_definitions,
    solar_angle_conversion,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    build_core_unit_conversion_registry,
)
from custom_components.heima.v3.runtime.read_binding_inventory import AttributeReadBinding
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_assessment import assess_sensor_reading
from custom_components.heima.v3.runtime.sensor_staging import stage_sensor_candidates
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

NOW = datetime(2026, 10, 28, 12, tzinfo=UTC)


def _sensors():
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    return core_solar_sensor_definitions(units)


def _read(sensor, raw, *, reported=NOW, present=True):
    return assess_sensor_reading(
        sensor,
        raw_available=present,
        raw=raw,
        observed_at=format_instant(NOW),
        last_reported=reported,
        live_unit=None,
        live_device_class=None,
        live_state_class=None,
    )


def test_core_sun_pair_has_exact_reserved_paths_claims_and_shared_conversion():
    elevation, azimuth = _sensors()
    assert (elevation.sensor_id, azimuth.sensor_id) == ("solar_elevation", "solar_azimuth")
    assert (elevation.fact_type, azimuth.fact_type) == (
        "external.solar_elevation",
        "external.solar_azimuth",
    )
    assert elevation.where == azimuth.where == Location("casa")
    assert (elevation.sensor_input.read.binding, azimuth.sensor_input.read.binding) == (
        AttributeReadBinding("sun.sun", "elevation"),
        AttributeReadBinding("sun.sun", "azimuth"),
    )
    assert elevation.sensor_input.unit_contract is azimuth.sensor_input.unit_contract
    assert elevation.sensor_input.unit_contract.conversion_ref == solar_angle_conversion().ref
    assert elevation.max_source_age == azimuth.max_source_age
    assert elevation.max_source_age.seconds == 1800
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    staged = stage_sensor_candidates(
        (elevation, azimuth),
        rooms=rooms,
        zones=stage_zones((), (), rooms=rooms),
        topology=stage_topology((), rooms=rooms),
    )
    assert len(staged.producers.state_claims) == 2


@pytest.mark.parametrize(
    "index, raw, available",
    [
        (0, "-90.001", False),
        (0, "-90", True),
        (0, "90", True),
        (0, "90.001", False),
        (1, "-0.001", False),
        (1, "0", True),
        (1, "360", True),
        (1, "360.001", False),
    ],
)
def test_solar_angle_bounds_apply_after_degree_conversion(index, raw, available):
    reading = _read(_sensors()[index], raw)
    assert reading.available is available
    assert ("numeric_out_of_bounds" in reading.diagnostics) is (not available)


@pytest.mark.parametrize(
    "seconds, available",
    [
        (1799.999999, True),
        (1800, True),
        (1800.000001, False),
    ],
)
def test_solar_source_age_has_inclusive_thirty_minute_boundary(seconds, available):
    reading = _read(_sensors()[0], "30", reported=NOW - timedelta(seconds=seconds))
    assert reading.available is available
    assert ("source_age_invalid" in reading.diagnostics) is (not available)


def test_either_missing_or_nonnumeric_angle_stays_unavailable():
    elevation, azimuth = _sensors()
    assert not _read(elevation, None, present=False).available
    assert not _read(azimuth, "bad").available
    assert _read(azimuth, "360").value == pytest.approx(2 * pi)


@given(st.floats(min_value=-90, max_value=90, allow_nan=False, allow_infinity=False))
@settings(max_examples=25)
def test_property_finite_elevation_in_declared_range_is_available(degrees):
    result = _read(_sensors()[0], degrees)
    assert result.available
    assert result.value == pytest.approx(degrees * pi / 180)
