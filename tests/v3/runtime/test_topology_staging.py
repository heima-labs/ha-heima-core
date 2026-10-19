"""Canonical Layer-1 Topology views derived from Room and Opening candidates."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology


def _rooms():
    return stage_rooms(
        (
            Room("inside", None, "Inside", 0),
            Room("upstairs", None, "Upstairs", 1),
            Room("garage", None, "Garage", 0),
            Room("garden", None, "Garden", 0, "exterior"),
        ),
        ha_area_names={},
    )


def test_connections_and_exposure_are_derived_and_sorted():
    staged = stage_topology(
        (
            Opening("z", "inside", "window", "north", "garden"),
            Opening("b", "inside", "door", other_side="outside"),
            Opening("a", "inside", "door_window", "south", "garage"),
            Opening("n", "inside", "window", "north"),
        ),
        rooms=_rooms(),
    )
    assert tuple(o.opening_id for o in staged.openings) == ("a", "b", "n", "z")
    assert tuple(c.opening_id for c in staged.connections) == ("a", "b")
    assert staged.exposure_by_room["inside"] == ("north",)
    assert staged.opening_faces_exterior("a") is False
    assert staged.opening_faces_exterior("b") is True
    assert staged.opening_faces_exterior("z") is True
    assert staged.floor_by_room["upstairs"] == 1
    assert staged.enclosure_by_room["garden"] == "exterior"
    with pytest.raises(TypeError):
        staged.floor_by_room["inside"] = 5


@pytest.mark.parametrize(
    ("opening", "message"),
    [
        (Opening("a", "missing", "door"), "owner Room"),
        (Opening("a", "inside", "door", other_side="missing"), "other-side Room"),
        (Opening("a", "inside", "passage"), "Passage"),
        (Opening("a", "garden", "passage", other_side="inside"), "Passage"),
        (Opening("a", "inside", "passage", "north", "garage"), "Passage"),
        (Opening("a", "inside", "window", other_side="upstairs"), "Between-floor"),
        (Opening("a", "inside", "door_window", other_side="upstairs"), "Between-floor"),
    ],
)
def test_invalid_spatial_opening_rejects_candidate(opening, message):
    with pytest.raises(ValueError, match=message):
        stage_topology((opening,), rooms=_rooms())


def test_duplicate_id_rejected_and_empty_topology_keeps_all_room_views():
    opening = Opening("a", "inside", "door")
    with pytest.raises(ValueError, match="Duplicate Opening"):
        stage_topology((opening, opening), rooms=_rooms())
    empty = stage_topology((), rooms=_rooms())
    assert empty.connections == ()
    assert empty.exposure_by_room == {key: () for key in _rooms().room_ids}


def test_passage_and_door_can_cross_floors_but_passage_never_faces_exterior():
    staged = stage_topology(
        (
            Opening("stairs", "inside", "passage", other_side="upstairs"),
            Opening("closable", "inside", "door", other_side="upstairs"),
        ),
        rooms=_rooms(),
    )
    assert len(staged.connections) == 2
    assert staged.opening_faces_exterior("stairs") is False


@given(st.permutations(("north", "south", "northwest")))
@settings(max_examples=6, derandomize=True)
def test_exposure_is_independent_of_opening_order(orientations):
    openings = tuple(
        Opening(str(index), "inside", "window", orientation)
        for index, orientation in enumerate(orientations)
    )
    staged = stage_topology(openings, rooms=_rooms())
    assert staged.exposure_by_room["inside"] == ("north", "northwest", "south")
