"""CA4-181 field-level preview contract."""

import pytest

from custom_components.heima.v3.runtime.object_diff import object_diff


@pytest.mark.spec("CA4-181/S1")
def test_actuator_hold_duration_change_is_one_leaf():
    result = object_diff(
        "layer2",
        "actuator",
        "lamp",
        "replace",
        {"hold_duration": 60, "channels": [{"id": "light"}]},
        {"hold_duration": 75, "channels": [{"id": "light"}]},
    )
    assert result == {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": "lamp",
        "operation": "replace",
        "fields": [{"field_path": "/hold_duration", "old": 60, "new": 75}],
    }


@pytest.mark.spec("CA4-181/S2")
def test_added_room_reports_each_leaf_with_absent_old():
    result = object_diff(
        "layer2",
        "room",
        "living",
        "add",
        None,
        {"room_id": "living", "ha_area_id": None, "where": {"scope": "room", "room_id": "living"}},
    )
    assert result["fields"] == [
        {"field_path": "/ha_area_id", "old": None, "new": None},
        {"field_path": "/room_id", "old": None, "new": "living"},
        {"field_path": "/where/room_id", "old": None, "new": "living"},
        {"field_path": "/where/scope", "old": None, "new": "room"},
    ]


@pytest.mark.spec("CA4-181/S3")
def test_removed_sensor_reports_each_leaf_with_absent_new():
    result = object_diff(
        "layer2",
        "sensor",
        "motion",
        "remove",
        {"mapping": {"on": True}, "channels": [{"id": "motion"}]},
        None,
    )
    assert result["fields"] == [
        {"field_path": "/channels/0/id", "old": "motion", "new": None},
        {"field_path": "/mapping/on", "old": True, "new": None},
    ]


def test_array_index_and_pointer_escape_are_preserved():
    result = object_diff(
        "layer2", "sensor", "x", "replace", {"a/b~c": [1, 2]}, {"a/b~c": [1, 3, 4]}
    )
    assert result["fields"] == [
        {"field_path": "/a~1b~0c/1", "old": 2, "new": 3},
        {"field_path": "/a~1b~0c/2", "old": None, "new": 4},
    ]


def test_removed_null_leaf_is_reported_as_absent_new():
    result = object_diff("layer2", "sensor", "x", "remove", {"default": None}, None)
    assert result["fields"] == [{"field_path": "/default", "old": None, "new": None}]


def test_array_paths_follow_numeric_visit_order_past_index_nine():
    result = object_diff(
        "layer2",
        "sensor",
        "x",
        "replace",
        {"items": list(range(12))},
        {"items": list(range(1, 13))},
    )
    assert [field["field_path"] for field in result["fields"]] == [
        f"/items/{index}" for index in range(12)
    ]


@pytest.mark.parametrize(
    "before,after",
    [
        ({"a": 1}, None),
        (None, {"a": 1}),
        ({"a": 1}, "simple"),
        ("simple", {"a": 1}),
        ([1, 2], "simple"),
        ("simple", [1, 2]),
    ],
)
def test_type_transition_reports_both_values_at_parent(before, after):
    result = object_diff("layer2", "sensor", "x", "replace", {"value": before}, {"value": after})
    assert result["fields"] == [{"field_path": "/value", "old": before, "new": after}]
