"""HA Sun observer identity follows the captured core location fields."""

from dataclasses import dataclass

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.solar_observer_location import (
    capture_ha_solar_observer_location,
)


@dataclass
class Config:
    latitude: object
    longitude: object
    elevation: object


@dataclass
class Home:
    config: Config


def _fingerprint(latitude=45.0, longitude=9.0, elevation=100.0):
    return capture_ha_solar_observer_location(Home(Config(latitude, longitude, elevation)))


def test_location_identity_is_stable_and_uses_all_three_observer_fields():
    baseline = _fingerprint()
    assert len(baseline) == 64
    assert baseline == _fingerprint()
    assert baseline != _fingerprint(latitude=46.0)
    assert baseline != _fingerprint(longitude=10.0)
    assert baseline != _fingerprint(elevation=101.0)


@pytest.mark.parametrize(
    "latitude, longitude, valid",
    [
        (-90, -180, True),
        (90, 180, True),
        (-90.000001, 0, False),
        (90.000001, 0, False),
        (0, -180.000001, False),
        (0, 180.000001, False),
    ],
)
def test_latitude_longitude_inclusive_boundaries(latitude, longitude, valid):
    if valid:
        assert len(_fingerprint(latitude, longitude)) == 64
    else:
        with pytest.raises(ValueError, match="finite coordinate"):
            _fingerprint(latitude, longitude)


@pytest.mark.parametrize("value", [None, True, "45", float("nan"), float("inf")])
def test_invalid_observer_value_rejects_before_staging(value):
    for axis in ("latitude", "longitude", "elevation"):
        values = {"latitude": 45.0, "longitude": 9.0, "elevation": 100.0}
        values[axis] = value
        with pytest.raises(ValueError, match=axis):
            _fingerprint(**values)


def test_numerically_equal_coordinates_have_one_identity():
    assert _fingerprint(0, -0.0, 100) == _fingerprint(-0.0, 0, 100.0)


@settings(max_examples=20, derandomize=True)
@given(
    st.floats(min_value=-90, max_value=90, allow_nan=False, allow_infinity=False),
    st.floats(min_value=-180, max_value=180, allow_nan=False, allow_infinity=False),
    st.floats(min_value=-1000, max_value=9000, allow_nan=False, allow_infinity=False),
)
def test_property_finite_observer_identity_is_deterministic(latitude, longitude, elevation):
    assert _fingerprint(latitude, longitude, elevation) == _fingerprint(
        latitude, longitude, elevation
    )
