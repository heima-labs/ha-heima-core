"""Room ids and semantic attributes remain Heima-owned candidate records."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.staging_error import StagingFailure


def test_explicit_room_without_ha_area_and_linked_room_stage_together():
    inside = Room("living", "area-living", None, 0)
    outside = Room("terrace", None, "Terrace", 0, "exterior")
    candidate = stage_rooms((inside, outside), ha_area_names={"area-living": "Living"})
    assert candidate.room_ids == frozenset({"living", "terrace"})
    assert candidate.by_id["terrace"].enclosure == "exterior"
    assert candidate.by_id["living"].floor == 0
    with pytest.raises(TypeError):
        candidate.by_id["living"] = outside


def test_no_area_requires_explicit_name_but_area_can_supply_fallback():
    with pytest.raises(ValueError, match="explicit name"):
        Room("orphan", None, None, 0)
    assert stage_rooms((Room("linked", "area-one", None, 0),), ha_area_names={"area-one": "One"})
    assert stage_rooms((Room("named", None, "One", 0),), ha_area_names={})


@pytest.mark.parametrize(
    ("rooms", "area_names", "message"),
    [
        ((Room("a", None, "A", 0), Room("a", None, "B", 0)), {}, "Duplicate Room id"),
        (
            (Room("a", "area", "A", 0), Room("b", "area", "B", 0)),
            {"area": "Area"},
            "Duplicate Room HA area",
        ),
        ((Room("a", "missing", "A", 0),), {}, "absent"),
        (
            (Room("a", None, " Café ", 0), Room("b", None, "CAFE\u0301", 1)),
            {},
            "Duplicate effective Room name",
        ),
        (
            (Room("a", "area", None, 0), Room("b", None, " LIVING ", 1)),
            {"area": "Living"},
            "Duplicate effective Room name",
        ),
    ],
)
def test_candidate_rejects_duplicate_identity_area_or_effective_name(rooms, area_names, message):
    with pytest.raises(ValueError, match=message):
        stage_rooms(rooms, ha_area_names=area_names)


def test_explicit_name_length_uses_nfc_characters_after_trim():
    assert Room("exact", None, "é" * 64, 0)
    assert Room("decomposed", None, "e\u0301" * 64, 0)
    with pytest.raises(ValueError, match="64"):
        Room("too-long", None, "é" * 65, 0)
    with pytest.raises(ValueError, match="empty"):
        Room("blank", None, "  \t  ", 0)


@pytest.mark.parametrize("floor", [True, 1.0, "0"])
def test_floor_must_be_a_nonboolean_integer(floor):
    with pytest.raises(StagingFailure, match="floor"):
        Room("room", None, "Room", floor)


@pytest.mark.parametrize("enclosure", ["roofed", None, True])
def test_enclosure_uses_closed_vocabulary(enclosure):
    with pytest.raises(ValueError, match="enclosure"):
        Room("room", None, "Room", 0, enclosure)


def test_empty_candidate_is_valid_and_does_not_invent_a_room():
    assert stage_rooms((), ha_area_names={}).room_ids == frozenset()


@given(ids=st.lists(st.text(alphabet="abc", min_size=1, max_size=4), unique=True, max_size=8))
@settings(max_examples=25)
def test_property_distinct_named_rooms_preserve_exact_ids_across_reordering(ids):
    rooms = tuple(Room(room_id, None, f"Room {room_id}", 0) for room_id in ids)
    first = stage_rooms(rooms, ha_area_names={})
    reversed_candidate = stage_rooms(tuple(reversed(rooms)), ha_area_names={})
    assert first.room_ids == reversed_candidate.room_ids == frozenset(ids)
    assert all(first.by_id[room_id] == reversed_candidate.by_id[room_id] for room_id in ids)
