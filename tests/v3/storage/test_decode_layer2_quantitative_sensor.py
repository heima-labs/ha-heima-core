"""Quantitative restart must revalidate core conversion and HA source units."""

import json
from dataclasses import replace
from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.numeric_interpretation import (
    Bucket,
    NumericInterpretation,
    RegisteredUnitConversion,
    UnitConversionRef,
    build_core_unit_conversion_registry,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from custom_components.heima.v3.storage.decode_layer2_quantitative_sensor import (
    decode_layer2_quantitative_sensors,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms

REF = UnitConversionRef("angle.degrees_to_radians.v1", "1")


def _registry(*, conversion=True):
    return build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}),
        (RegisteredUnitConversion(REF, "deg", "rad", lambda value: value * pi / 180),)
        if conversion
        else (),
    )


def _archive(*, source="state", bucket=False, upper=pi / 2):
    registry = _registry()
    binding = (
        StateReadBinding("sensor.angle")
        if source == "state"
        else AttributeReadBinding("sensor.angle", "angle")
    )
    unit = stage_quantitative_unit_contract(
        source_unit="deg",
        canonical_unit="rad",
        source_unit_authority="ha_state_metadata"
        if source == "state"
        else "declared_attribute_contract",
        conversion_ref=REF,
        registry=registry,
    )
    interpretation = (
        stage_bucket_interpretation((Bucket("low", upper), Bucket("high", None)))
        if bucket
        else NumericInterpretation()
    )
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("angle", binding),
            interpretation,
            unit_contract=unit,
            expected_unit="deg",
            staged_source_unit="deg" if source == "state" else None,
        ),
        Location("casa"),
        "lab.angle",
        numeric_bounds=None if bucket else (0, pi),
        recovery_observation="observed",
    )
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            (sensor,),
            (),
            (),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot(
            {},
            (),
            frozenset(),
            frozenset(),
            {},
            {"sensor.angle": "deg"} if source == "state" else {},
        ),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    return read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    ), candidate


@pytest.mark.parametrize("source", ["state", "attribute"])
@pytest.mark.parametrize("bucket", [False, True])
def test_quantitative_archive_restages_with_same_fingerprint(source, bucket):
    archive, original = _archive(source=source, bucket=bucket)
    decoded = decode_layer2_quantitative_sensors(
        archive,
        _registry(),
        staged_source_units={"sensor.angle": "deg"} if source == "state" else {},
    )
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    staged = stage_sensor_candidates(
        decoded.sensors,
        rooms=rooms,
        zones=stage_zones((), (), rooms=rooms),
        topology=stage_topology((), rooms=rooms),
    )
    assert staged.semantic_fingerprints == original.sensors.semantic_fingerprints
    actual = decoded.sensors[0].sensor_input.decode("180").value
    if bucket:
        assert actual == "high"
    else:
        assert actual == pytest.approx(pi)


@pytest.mark.parametrize(
    ("registry", "units", "error"),
    [
        (_registry(conversion=False), {"sensor.angle": "deg"}, "conversion"),
        (_registry(), {}, "staged source"),
        (_registry(), {"sensor.angle": "rad"}, "staged source"),
    ],
)
def test_missing_converter_or_changed_ha_unit_rejects(registry, units, error):
    archive, _ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_quantitative_sensors(archive, registry, staged_source_units=units)


def test_attribute_unit_does_not_use_enclosing_state_metadata():
    archive, _ = _archive(source="attribute")
    decoded = decode_layer2_quantitative_sensors(
        archive, _registry(), staged_source_units={"sensor.angle": "rad"}
    )
    assert decoded.sensors[0].sensor_input.unit_contract.source_unit == "deg"


@pytest.mark.parametrize("units", [{}, {"sensor.angle": "rad"}])
def test_candidate_rechecks_prepared_state_sensor_against_fresh_snapshot(units):
    _, original = _archive()
    definitions = RegistryDefinitions(
        (Room("living", "living", "Living", 0),),
        (),
        (),
        (),
        (),
        original.sensors.sensors,
        (),
        (),
        (),
        GuestStayDefaults(("living",)),
    )
    with pytest.raises(ValueError, match="candidate snapshot"):
        stage_test_registry_candidate(
            "layer2-g2",
            definitions,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {}, units),
            core_channel_bindings=(),
        )


def _tamper(archive, edit):
    root = json.loads(archive.definitions_bytes)
    edit(root["$fields"]["sensors"][0])
    return replace(archive, definitions_bytes=canonical_json_bytes(root))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["unit_contract"][
                "$fields"
            ].update({"canonical_unit": "deg"}),
            "Identity",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["unit_contract"]["$fields"][
                "conversion_ref"
            ]["$fields"].update({"version": "2"}),
            "conversion",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"].update(
                {"$type": "unknown"}
            ),
            "interpretation",
        ),
        (lambda item: item["$fields"].update({"numeric_bounds": [2, 1]}), "ordered"),
    ],
)
def test_quantitative_archive_invalid_shapes_reject(edit, error):
    archive, _ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_quantitative_sensors(
            _tamper(archive, edit), _registry(), staged_source_units={"sensor.angle": "deg"}
        )


@given(st.floats(min_value=-1000, max_value=1000, allow_nan=False, allow_infinity=False))
@settings(max_examples=20)
def test_bucket_threshold_survives_archive_roundtrip(upper):
    archive, _ = _archive(bucket=True, upper=upper)
    decoded = decode_layer2_quantitative_sensors(
        archive, _registry(), staged_source_units={"sensor.angle": "deg"}
    )
    assert decoded.sensors[0].sensor_input.interpretation.buckets[0].upper_bound == upper
