"""Closed staging error metadata for Room, Person and registry candidates."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime import registry_candidate as candidate_module
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.fusion_staging import FactRef, FormulaStrategy, FusionRule
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import stage_registry_candidate
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from tests.v3.support.registry_candidate import definitions, sensor, snapshot


def assert_failure(action, code, path, params=None, identity=None):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (code, path, params or {})
    if identity is not None:
        assert (failure.owner_layer, failure.object_kind, failure.object_id) == identity


@pytest.mark.parametrize(
    ("action", "code", "path", "params"),
    [
        (lambda: Room("", None, "A", 0), "required", "/room_id", {}),
        (lambda: Room("a", "", "A", 0), "required", "/ha_area_id", {}),
        (lambda: Room("a", None, None, 0), "required", "/display_name", {}),
        (lambda: Room("a", None, "  ", 0), "required", "/display_name", {}),
        (lambda: Room("a", None, "x" * 65, 0), "out_of_range", "/display_name", {"max": 64}),
        (lambda: Room("a", None, "A", True), "invalid_type", "/floor", {}),
        (lambda: Room("a", None, "A", 0, "other"), "invalid_value", "/enclosure", {}),
        (lambda: Room("\ud800", None, "A", 0), "invalid_value", "/room_id", {}),
        (lambda: Room("a", None, "\ud800", 0), "invalid_value", "/display_name", {}),
        (lambda: stage_rooms((), ha_area_names=None), "invalid_type", None, {}),
        (lambda: stage_rooms((), ha_area_names={"": "A"}), "required", None, {}),
        (lambda: stage_rooms((), ha_area_names={"a": " "}), "required", None, {}),
        (lambda: stage_rooms((), ha_area_names={"a": "\ud800"}), "invalid_value", None, {}),
        (
            lambda: stage_rooms(
                (Room("a", None, "A", 0), Room("a", None, "B", 0)), ha_area_names={}
            ),
            "duplicate",
            "/room_id",
            {},
        ),
        (
            lambda: stage_rooms((Room("a", "missing", "A", 0),), ha_area_names={}),
            "unknown_reference",
            "/ha_area_id",
            {"reference_kind": "ha_area"},
        ),
        (
            lambda: stage_rooms(
                (Room("a", "x", "A", 0), Room("b", "x", "B", 0)), ha_area_names={"x": "X"}
            ),
            "duplicate",
            "/ha_area_id",
            {},
        ),
        (
            lambda: stage_rooms(
                (Room("a", None, "A", 0), Room("b", None, "a", 0)), ha_area_names={}
            ),
            "duplicate",
            None,
            {},
        ),
        (
            lambda: stage_rooms(
                (Room("a", "x", None, 0), Room("b", None, "x", 0)), ha_area_names={"x": "X"}
            ),
            "duplicate",
            None,
            {},
        ),
    ],
)
@pytest.mark.spec("CA4-180/S3")
def test_room_codes_paths_and_params(action, code, path, params):
    assert_failure(action, code, path, params)


@pytest.mark.parametrize(
    ("action", "code", "path", "params"),
    [
        (lambda: Person("", "resident", None), "required", "/ha_person_id", {}),
        (lambda: Person("p", "other", None), "invalid_value", "/household_role", {}),
        (lambda: Person("p", "resident", ""), "required", "/ha_user_id", {}),
        (lambda: Person("\ud800", "resident", None), "invalid_value", "/ha_person_id", {}),
        (lambda: Person("p", "resident", "\ud800"), "invalid_value", "/ha_user_id", {}),
        (
            lambda: stage_persons((), ha_person_ids=frozenset({""}), ha_user_ids=frozenset()),
            "required",
            None,
            {},
        ),
        (
            lambda: stage_persons((), ha_person_ids=frozenset(), ha_user_ids=frozenset({""})),
            "required",
            None,
            {},
        ),
        (
            lambda: stage_persons((), ha_person_ids=frozenset({"\ud800"}), ha_user_ids=frozenset()),
            "invalid_value",
            None,
            {},
        ),
        (
            lambda: stage_persons((), ha_person_ids=frozenset(), ha_user_ids=frozenset({"\ud800"})),
            "invalid_value",
            None,
            {},
        ),
        (
            lambda: stage_persons(
                (Person("p", "resident", None),), ha_person_ids=frozenset(), ha_user_ids=frozenset()
            ),
            "unknown_reference",
            "/ha_person_id",
            {"reference_kind": "ha_person"},
        ),
        (
            lambda: stage_persons(
                (Person("p", "resident", None), Person("p", "guest", None)),
                ha_person_ids=frozenset({"p"}),
                ha_user_ids=frozenset(),
            ),
            "duplicate",
            "/ha_person_id",
            {},
        ),
        (
            lambda: stage_persons(
                (Person("p", "resident", "u"),),
                ha_person_ids=frozenset({"p"}),
                ha_user_ids=frozenset(),
            ),
            "unknown_reference",
            "/ha_user_id",
            {"reference_kind": "ha_user"},
        ),
        (
            lambda: stage_persons(
                (Person("p", "resident", "u"), Person("q", "guest", "u")),
                ha_person_ids=frozenset({"p", "q"}),
                ha_user_ids=frozenset({"u"}),
            ),
            "duplicate",
            "/ha_user_id",
            {},
        ),
    ],
)
def test_person_codes_paths_and_params(action, code, path, params):
    assert_failure(action, code, path, params)


def test_room_and_person_stage_failures_keep_object_identity():
    assert_failure(
        lambda: stage_rooms((Room("r", "missing", None, 0),), ha_area_names={}),
        "unknown_reference",
        "/ha_area_id",
        {"reference_kind": "ha_area"},
        ("layer2", "room", "r"),
    )
    assert_failure(
        lambda: stage_persons(
            (Person("p", "resident", None),), ha_person_ids=frozenset(), ha_user_ids=frozenset()
        ),
        "unknown_reference",
        "/ha_person_id",
        {"reference_kind": "ha_person"},
        ("layer2", "person", "p"),
    )


def test_every_room_stage_failure_binds_the_offending_room():
    cases = (
        ((Room("r", None, "A", 0), Room("r", None, "B", 0)), {}, "duplicate", "/room_id", "r"),
        (
            (Room("a", "x", "A", 0), Room("b", "x", "B", 0)),
            {"x": "X"},
            "duplicate",
            "/ha_area_id",
            "b",
        ),
        ((Room("a", None, "A", 0), Room("b", None, "a", 0)), {}, "duplicate", None, "b"),
        (
            (Room("a", "x", None, 0), Room("b", "y", None, 0)),
            {"x": "A", "y": "a"},
            "duplicate",
            None,
            "b",
        ),
    )
    for rooms, names, code, path, object_id in cases:
        assert_failure(
            lambda: stage_rooms(rooms, ha_area_names=names),
            code,
            path,
            identity=("layer2", "room", object_id),
        )
    invalid = Room("r", None, "R", 0)
    object.__setattr__(invalid, "floor", True)
    assert_failure(
        lambda: stage_rooms((invalid,), ha_area_names={}),
        "invalid_type",
        "/floor",
        identity=("layer2", "room", "r"),
    )


def test_every_person_stage_failure_binds_the_offending_person():
    cases = (
        (
            (Person("p", "resident", None), Person("p", "guest", None)),
            frozenset({"p"}),
            frozenset(),
            "duplicate",
            "/ha_person_id",
            "p",
        ),
        (
            (Person("p", "resident", "missing"),),
            frozenset({"p"}),
            frozenset(),
            "unknown_reference",
            "/ha_user_id",
            "p",
        ),
        (
            (Person("p", "resident", "u"), Person("q", "guest", "u")),
            frozenset({"p", "q"}),
            frozenset({"u"}),
            "duplicate",
            "/ha_user_id",
            "q",
        ),
    )
    for persons, person_ids, user_ids, code, path, object_id in cases:
        assert_failure(
            lambda: stage_persons(persons, ha_person_ids=person_ids, ha_user_ids=user_ids),
            code,
            path,
            {"reference_kind": "ha_user"} if code == "unknown_reference" else {},
            identity=("layer2", "person", object_id),
        )
    invalid = Person("p", "resident", None)
    object.__setattr__(invalid, "household_role", "other")
    assert_failure(
        lambda: stage_persons((invalid,), ha_person_ids=frozenset({"p"}), ha_user_ids=frozenset()),
        "invalid_value",
        "/household_role",
        identity=("layer2", "person", "p"),
    )


def test_long_ha_room_name_is_valid_for_staging():
    assert stage_rooms(
        (Room("r", "area", None, 0),), ha_area_names={"area": "A" * 65}
    ).room_ids == {"r"}


def test_nested_room_error_is_bound_to_its_edit():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "r",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "room_id": "r",
            "ha_area_id": None,
            "display_name": " ",
            "floor": 0,
            "enclosure": "interior",
        },
    }
    assert_failure(
        lambda: decode_change_set({"base_composed_generation_id": None, "edits": [edit]}),
        "required",
        "/display_name",
        identity=("layer2", "room", "r"),
    )


def test_registry_candidate_own_codes_and_propagated_room_error():
    base = definitions()
    snap = snapshot()

    def stage(generation_id, defs=base, ha_snap=snap):
        return stage_registry_candidate(generation_id, defs, ha_snap, core_channel_bindings=())

    assert_failure(lambda: stage(""), "required", None)
    assert_failure(
        lambda: stage("g", replace(base, sensors=(sensor("household.guest_stay"),))),
        "unsupported",
        None,
    )
    assert_failure(
        lambda: stage("g", replace(base, rooms=(Room("r", "missing", None, 0),))),
        "unknown_reference",
        "/ha_area_id",
        {"reference_kind": "ha_area"},
        ("layer2", "room", "r"),
    )
    solar = FusionRule(
        "solar",
        (FactRef("lab.status", Location("room", room_id="living")),),
        FormulaStrategy("environment.solar_incidence.v1"),
        "lab.solar",
        Location("room", room_id="living"),
    )
    assert_failure(
        lambda: stage("g", replace(base, fusions=(solar,))),
        "unknown_reference",
        None,
    )


def test_registry_candidate_detects_ha_unit_snapshot_conflict():
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    contract = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    sensor_input = stage_sensor_input(
        StagedSensorRead("temperature", StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=contract,
        expected_unit="°C",
        staged_source_unit="°C",
    )
    measured = SensorDefinition(sensor_input, Location("room", room_id="living"), "lab.temperature")
    assert_failure(
        lambda: stage_registry_candidate(
            "g",
            definitions(sensors=(sensor(), measured)),
            snapshot(sensor_state_units={"sensor.temperature": "°F"}),
            core_channel_bindings=(),
        ),
        "conflict",
        "/entity_id",
        identity=("layer2", "sensor", "temperature"),
    )


def test_registry_without_solar_formula_ignores_solar_snapshot_fingerprint():
    candidate = stage_registry_candidate(
        "g",
        definitions(),
        snapshot(solar_observer_location_fingerprint="observer"),
        core_channel_bindings=(),
    )
    assert candidate.solar_observer_location_fingerprint is None


def test_registry_candidate_rejects_inconsistent_ha_unit_binding(monkeypatch):
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    contract = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    sensor_input = stage_sensor_input(
        StagedSensorRead("temperature", StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=contract,
        expected_unit="°C",
        staged_source_unit="°C",
    )
    measured = SensorDefinition(sensor_input, Location("room", room_id="living"), "lab.temperature")
    original = candidate_module.stage_sensor_candidates

    def inconsistent(*args, **kwargs):
        staged = original(*args, **kwargs)
        object.__setattr__(
            staged.sensors[0].sensor_input.read,
            "binding",
            AttributeReadBinding("sensor.temperature", "value"),
        )
        return staged

    monkeypatch.setattr(candidate_module, "stage_sensor_candidates", inconsistent)
    assert_failure(
        lambda: stage_registry_candidate(
            "g",
            definitions(sensors=(measured,)),
            snapshot(),
            core_channel_bindings=(),
        ),
        "invalid_value",
        "/entity_id",
        identity=("layer2", "sensor", "temperature"),
    )
