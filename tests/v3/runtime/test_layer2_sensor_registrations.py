"""Layer-2 Sensor source registrations come only from staged candidate semantics."""

from dataclasses import replace

from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.layer2_sensor_registrations import (
    layer2_sensor_registrations,
)
from tests.v3.support.registry_candidate import definitions as _definitions
from tests.v3.support.registry_candidate import sensor as _sensor
from tests.v3.support.registry_candidate import stage as _stage
from tests.v3.support.registry_solar_candidate import stage as _solar_stage


def test_zero_one_and_solar_pair_registration_counts():
    assert layer2_sensor_registrations(_stage()) == ()
    one = layer2_sensor_registrations(_stage(_definitions(sensors=(_sensor(),))))
    assert len(one) == 1 and one[0].source.source_id == "status"
    solar = _solar_stage()
    pair = layer2_sensor_registrations(solar)
    assert tuple(record.source.source_id for record in pair) == ("solar_elevation", "solar_azimuth")
    assert tuple(record.claim.fact_type for record in pair) == (
        "external.solar_elevation",
        "external.solar_azimuth",
    )


def test_source_identity_uses_exact_sensor_execution_fingerprint():
    candidate = _solar_stage()
    for record in layer2_sensor_registrations(candidate):
        source = record.source
        assert source.kind == "sensor"
        assert source.source_id in candidate.sensors.by_id
        assert (
            source.configuration_fingerprint
            == candidate.sensors.semantic_fingerprints[source.source_id]
        )
        assert source.actor_type == "heima"
        assert source.route_fingerprint is None


def test_presentation_name_change_does_not_change_source_semantics():
    plain = _stage(_definitions(sensors=(_sensor(),)))
    named = _stage(_definitions(sensors=(replace(_sensor(), display_name="Window"),)))
    assert layer2_sensor_registrations(plain) == layer2_sensor_registrations(named)
    assert plain.definition_fingerprint != named.definition_fingerprint


@settings(max_examples=12, derandomize=True)
@given(st.floats(min_value=0, max_value=1, allow_nan=False, allow_infinity=False))
def test_property_reliability_change_tracks_staged_execution(reliability):
    candidate = _stage(_definitions(sensors=(replace(_sensor(), reliability=reliability),)))
    registration = layer2_sensor_registrations(candidate)[0]
    assert (
        registration.source.configuration_fingerprint
        == candidate.sensors.semantic_fingerprints["status"]
    )
    assert registration == layer2_sensor_registrations(candidate)[0]
