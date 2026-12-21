"""CA4-153/154 Sensor contracts derive from staged interpretation, not live values."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.numeric_interpretation import (
    Bucket,
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.person_state_interpretation import PersonStateInterpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.sensor_value_contract import derive_sensor_value_contract
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

HOUSE = Location("casa")


def _unit():
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    return stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )


def _stage(sensor):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    return stage_sensor_candidates(
        (sensor,), rooms=rooms, zones=zones, topology=stage_topology((), rooms=rooms)
    )


@pytest.mark.parametrize(
    "mapping, default, expected",
    [
        ({"on": True}, False, FactValueContract("boolean")),
        ({"on": True}, True, FactValueContract("boolean")),
        ({"on": "present"}, "absent", FactValueContract("categorical", ("absent", "present"))),
        ({}, "idle", FactValueContract("categorical", ("idle",))),
    ],
)
def test_mapping_contract_is_closed_over_values_and_default(mapping, default, expected):
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("sensor.status")),
            stage_mapping_interpretation(mapping, default=default),
        ),
        HOUSE,
        "lab.status",
    )
    assert derive_sensor_value_contract(sensor.sensor_input) == expected
    staged = _stage(sensor)
    assert staged.value_contracts[(sensor.fact_type, HOUSE)] == expected
    with pytest.raises(TypeError):
        staged.value_contracts[(sensor.fact_type, HOUSE)] = FactValueContract("boolean")


def test_numeric_bucket_calendar_and_person_contracts():
    state = StagedSensorRead("temperature", StateReadBinding("sensor.temperature"))
    numeric = stage_sensor_input(
        state,
        NumericInterpretation(),
        unit_contract=_unit(),
        expected_unit="°C",
        staged_source_unit="°C",
    )
    bucket = stage_sensor_input(
        state,
        stage_bucket_interpretation((Bucket("cold", 18), Bucket("warm", None))),
        unit_contract=_unit(),
        expected_unit="°C",
        staged_source_unit="°C",
    )
    calendar = stage_sensor_input(
        StagedSensorRead("calendar", CalendarWindowReadBinding("calendar.home")),
        stage_calendar_interpretation(
            stage_keyword_classifier(
                {"travel": ["trip"], "guest": ["visitor"]}, ["travel", "guest"]
            )
        ),
    )
    person = stage_sensor_input(
        StagedSensorRead("person", StateReadBinding("person.alex")), PersonStateInterpretation()
    )
    assert derive_sensor_value_contract(numeric) == FactValueContract(
        "numeric", canonical_unit="°C"
    )
    assert derive_sensor_value_contract(bucket) == FactValueContract(
        "categorical", ("cold", "warm")
    )
    assert derive_sensor_value_contract(calendar) == FactValueContract(
        "categorical", ("guest", "travel")
    )
    assert derive_sensor_value_contract(person) == FactValueContract("boolean")


@given(st.sets(st.text(alphabet="abc", min_size=1, max_size=5), min_size=1, max_size=8))
@settings(max_examples=20)
def test_property_categorical_contract_survives_raw_key_permutation(values):
    labels = sorted(values)
    mapping = {f"raw_{index}": label for index, label in enumerate(labels)}
    read = StagedSensorRead("category", StateReadBinding("sensor.category"))
    forward = stage_sensor_input(read, stage_mapping_interpretation(mapping))
    reverse = stage_sensor_input(
        read, stage_mapping_interpretation(dict(reversed(tuple(mapping.items()))))
    )
    assert derive_sensor_value_contract(forward) == derive_sensor_value_contract(reverse)
