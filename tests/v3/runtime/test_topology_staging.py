"""Canonical Layer-1 Topology views derived from Room and Opening candidates."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from tests.v3.support.room_builders import stage_test_rooms


def _rooms():
    return stage_test_rooms(
        (
            Room("inside", "inside", "Inside", 0),
            Room("upstairs", "upstairs", "Upstairs", 1),
            Room("garage", "garage", "Garage", 0),
            Room("garden", "garden", "Garden", 0, "exterior"),
        ),
        ha_area_names={},
    )


def test_connections_and_exposure_are_derived_and_sorted():
    staged = stage_topology(
        (
            Opening("z", "inside", "window", "north", "garden", "Garden window"),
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


@pytest.mark.parametrize(
    ("left", "right"),
    [(" Exit ", "exit"), ("Café", "Cafe\u0301"), ("NORTH", "north")],
)
def test_explicit_opening_names_collide_within_owner_room(left, right):
    with pytest.raises(ValueError, match="Duplicate Opening display name"):
        stage_topology(
            (
                Opening("a", "inside", "door", display_name=left),
                Opening("b", "inside", "window", display_name=right),
            ),
            rooms=_rooms(),
        )


def test_same_explicit_opening_name_in_different_rooms_is_valid():
    staged = stage_topology(
        (
            Opening("a", "inside", "door", display_name="Exit"),
            Opening("b", "garage", "door", display_name=" exit "),
        ),
        rooms=_rooms(),
    )
    assert len(staged.openings) == 2


def test_same_composed_opening_ref_collides_independent_of_live_room_name():
    openings = (
        Opening("a", "inside", "window", "north"),
        Opening("b", "inside", "window", "north"),
    )
    for area_name in ("Kitchen", "Cucina"):
        rooms = stage_test_rooms(
            (Room("inside", "area", None, 0),), ha_area_names={"area": area_name}
        )
        with pytest.raises(ValueError, match="Duplicate composed Opening"):
            stage_topology(openings, rooms=rooms)
    assert len(stage_topology((openings[0],), rooms=_rooms()).openings) == 1
    assert (
        len(
            stage_topology(
                (openings[0], Opening("b", "garage", "window", "north")), rooms=_rooms()
            ).openings
        )
        == 2
    )
    assert (
        len(
            stage_topology(
                (openings[0], Opening("b", "inside", "window", "south")), rooms=_rooms()
            ).openings
        )
        == 2
    )
    assert (
        len(
            stage_topology(
                (openings[0], Opening("b", "inside", "window", "north", display_name="Second")),
                rooms=_rooms(),
            ).openings
        )
        == 2
    )


@given(st.permutations(("a", "b")))
@settings(max_examples=2)
def test_composed_collision_is_independent_of_input_order(ids):
    with pytest.raises(ValueError, match="Duplicate composed Opening"):
        stage_topology(
            tuple(Opening(id_, "inside", "window", "north") for id_ in ids), rooms=_rooms()
        )


def test_distinct_explicit_opening_names_in_one_room_are_valid():
    staged = stage_topology(
        (
            Opening("a", "inside", "door", display_name="Entrance"),
            Opening("b", "inside", "window", display_name="Window"),
        ),
        rooms=_rooms(),
    )
    assert len(staged.openings) == 2


def test_explicit_opening_name_length_boundary():
    assert (
        len(
            stage_topology(
                (Opening("a", "inside", "door", display_name="x" * 64),), rooms=_rooms()
            ).openings
        )
        == 1
    )
    with pytest.raises(ValueError, match="64 Unicode characters"):
        Opening("a", "inside", "door", display_name="x" * 65)


@given(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=1, max_size=10))
@settings(max_examples=30, derandomize=True)
def test_ascii_case_variants_of_explicit_opening_names_always_collide(name):
    with pytest.raises(ValueError, match="Duplicate Opening display name"):
        stage_topology(
            (
                Opening("a", "inside", "door", display_name=name),
                Opening("b", "inside", "window", display_name=name.lower()),
            ),
            rooms=_rooms(),
        )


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
