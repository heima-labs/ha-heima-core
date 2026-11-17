"""R1 validators carry closed error semantics before the websocket boundary."""

import ast
from pathlib import Path

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_staging import ActuatorChannel, ActuatorDefinition
from custom_components.heima.v3.runtime.change_set_staging import _actuator, decode_change_set
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.staging_error import StagingFailure


def test_room_floor_reports_typed_field_error():
    with pytest.raises(StagingFailure) as failure:
        Room("living", None, "Living", True)
    assert failure.value.code == "invalid_type"
    assert failure.value.field_path == "/floor"
    assert failure.value.params == {}


@pytest.mark.parametrize(
    ("make_failure", "code", "field_path", "params"),
    [
        (lambda: Room("", None, "Living", 0), "required", "/room_id", {}),
        (lambda: Room("living", None, "Living", 0, "roofed"), "invalid_value", "/enclosure", {}),
        (lambda: Room("living", None, "X" * 65, 0), "out_of_range", "/display_name", {"max": 64}),
        (
            lambda: stage_rooms((Room("living", "missing", None, 0),), ha_area_names={}),
            "unknown_reference",
            "/ha_area_id",
            {"reference_kind": "ha_area"},
        ),
        (
            lambda: stage_rooms(
                (Room("living", None, "Living", 0), Room("living", None, "Other", 0)),
                ha_area_names={},
            ),
            "duplicate",
            "/room_id",
            {},
        ),
        (lambda: Person("person", "visitor", None), "invalid_value", "/household_role", {}),
        (
            lambda: decode_change_set(
                {
                    "base_composed_generation_id": None,
                    "edits": [
                        {
                            "owner_layer": "layer2",
                            "object_kind": "room",
                            "object_id": "living",
                            "operation": "replace",
                            "expected_fingerprint": None,
                            "payload": {},
                        }
                    ],
                }
            ),
            "unsupported",
            None,
            {},
        ),
    ],
)
def test_closed_codes_and_paths(make_failure, code, field_path, params):
    with pytest.raises(StagingFailure) as captured:
        make_failure()
    assert (captured.value.code, captured.value.field_path, captured.value.params) == (
        code,
        field_path,
        params,
    )


def test_channel_array_index_survives_nested_validation():
    channel = {
        "controlled_channel": "on_off",
        "channel_kind": "light",
        "observable_state_contract_id": "light_state_v1",
        "actuation_adapter_id": "ha_light_v1",
        "hold_scope": "channel",
    }
    from tests.v3.adapters.ha.test_first_start_change_set import _change_set

    payload = next(
        edit["payload"] for edit in _change_set()["edits"] if edit["object_kind"] == "actuator"
    )
    with pytest.raises(StagingFailure) as captured:
        _actuator({**payload, "channels": [channel, {**channel, "controlled_channel": ""}]})
    assert captured.value.code == "required"
    assert captured.value.field_path == "/channels/1/controlled_channel"


def test_decode_loop_binds_conflict_to_the_edit_reference():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "other",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "room_id": "living",
            "ha_area_id": None,
            "display_name": "Living",
            "floor": 0,
            "enclosure": "interior",
        },
    }
    with pytest.raises(StagingFailure) as captured:
        decode_change_set({"base_composed_generation_id": None, "edits": [edit]})
    error = captured.value.as_error().as_dict()
    assert error == {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "other",
        "field_path": "/room_id",
        "code": "conflict",
        "params": {},
    }


@pytest.mark.parametrize(
    ("make_failure", "code", "path", "params"),
    [
        (
            lambda: stage_persons(
                (Person("missing", "guest", None),),
                ha_person_ids=frozenset(),
                ha_user_ids=frozenset(),
            ),
            "unknown_reference",
            "/ha_person_id",
            {"reference_kind": "ha_person"},
        ),
        (
            lambda: stage_persons(
                (Person("p1", "resident", "u1"), Person("p2", "guest", "u1")),
                ha_person_ids=frozenset({"p1", "p2"}),
                ha_user_ids=frozenset({"u1"}),
            ),
            "duplicate",
            "/ha_user_id",
            {},
        ),
        (
            lambda: ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1", "unknown"),
            "invalid_value",
            "/hold_scope",
            {},
        ),
        (
            lambda: ActuatorDefinition("lamp", "invalid", Location("room", room_id="living")),
            "invalid_value",
            "/entity_id",
            {},
        ),
    ],
)
def test_person_and_actuator_metadata(make_failure, code, path, params):
    with pytest.raises(StagingFailure) as captured:
        make_failure()
    assert (captured.value.code, captured.value.field_path, captured.value.params) == (
        code,
        path,
        params,
    )


@pytest.mark.parametrize(
    "name",
    (
        "change_set_staging.py",
        "room_staging.py",
        "sensor_staging.py",
        "person_staging.py",
        "actuator_staging.py",
        "registry_candidate.py",
    ),
)
def test_r1_validator_has_no_untyped_value_error(name):
    source = Path("custom_components/heima/v3/runtime") / name
    tree = ast.parse(source.read_text())
    untyped = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Raise)
        and isinstance(node.exc, ast.Call)
        and isinstance(node.exc.func, ast.Name)
        and node.exc.func.id == "ValueError"
    ]
    assert untyped == []


def test_as_error_logs_the_internal_reason_at_debug_only(caplog) -> None:
    failure = StagingFailure("invalid_value", "/unit", "Unit must be lx").bind(
        "layer2", "sensor", "lux_cucina"
    )
    with caplog.at_level("DEBUG", logger="custom_components.heima.v3.runtime.staging_error"):
        error = failure.as_error()
    assert error.as_dict()["params"] == {}
    assert "Unit must be lx" not in str(error.as_dict())
    assert [(record.levelname, record.getMessage()) for record in caplog.records] == [
        (
            "DEBUG",
            "Staging rejected layer2 sensor lux_cucina at /unit: invalid_value (Unit must be lx)",
        )
    ]
