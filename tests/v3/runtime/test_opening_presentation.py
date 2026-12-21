"""One en/it label source drives Opening collision keys and live rendering."""

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.formula_topology_view import freeze_formula_topology
from custom_components.heima.v3.runtime.opening_presentation import (
    _EN_ORIENTATION,
    _EN_TYPE,
    _IT_ORIENTATION,
    _IT_TYPE,
    SHIPPED_OPENING_LOCALES,
    opening_composed_collision_key,
    opening_translated_prefix,
    render_opening_name,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from tests.v3.support.room_builders import stage_test_rooms


@pytest.mark.parametrize(
    ("locale", "types", "orientations"),
    [("en", _EN_TYPE, _EN_ORIENTATION), ("it", _IT_TYPE, _IT_ORIENTATION)],
)
def test_panel_opening_labels_match_staging_tables(locale, types, orientations):
    locale_path = Path(__file__).resolve().parents[3] / "frontend" / "locales" / f"{locale}.json"
    panel_labels = json.loads(locale_path.read_text(encoding="utf-8"))
    for opening_type, label in types.items():
        assert panel_labels[f"opening_type.{opening_type}"] == label
    for orientation, label in orientations.items():
        assert panel_labels[f"opening_orientation.{orientation}"] == label


def _room(*, name=None, area_name="Kitchen"):
    return stage_test_rooms(
        (Room("kitchen", "area-kitchen", name, 0),), ha_area_names={"area-kitchen": area_name}
    )


def test_north_window_renders_from_current_effective_room_name_in_both_locales():
    opening = Opening("north", "kitchen", "window", "north")
    rooms = _room()
    topology = stage_topology((opening,), rooms=rooms)
    before = freeze_formula_topology(topology).fingerprint
    assert (
        render_opening_name(
            opening, rooms, locale="en", live_area_names={"area-kitchen": "Kitchen"}
        )
        == "North window · Kitchen"
    )
    assert (
        render_opening_name(opening, rooms, locale="it", live_area_names={"area-kitchen": "Cucina"})
        == "Finestra nord · Cucina"
    )
    assert (
        render_opening_name(opening, rooms, locale="en", live_area_names={"area-kitchen": "Galley"})
        == "North window · Galley"
    )
    assert opening_composed_collision_key(opening, "en") == ("north window", "kitchen")
    assert opening_composed_collision_key(opening, "it") == ("finestra nord", "kitchen")
    assert (
        freeze_formula_topology(
            stage_topology((opening,), rooms=_room(area_name="Galley"))
        ).fingerprint
        == before
    )


def test_explicit_opening_name_uses_its_text_without_room_lookup():
    opening = Opening("north", "kitchen", "window", "north", display_name="  Shade  ")
    assert render_opening_name(opening, _room(), locale="en", live_area_names={}) == "Shade"


@pytest.mark.parametrize("length", [63, 64, 65])
def test_live_area_name_is_truncated_after_64_unicode_characters(length):
    opening = Opening("north", "kitchen", "window", "north")
    assert (
        render_opening_name(
            opening, _room(), locale="en", live_area_names={"area-kitchen": "X" * length}
        )
        == f"North window · {'X' * min(length, 64)}"
    )


def test_live_area_name_normalizes_before_the_64_character_limit():
    opening = Opening("north", "kitchen", "window", "north")
    assert (
        render_opening_name(
            opening,
            _room(),
            locale="en",
            live_area_names={"area-kitchen": "X" * 63 + "e\u0301Y"},
        )
        == "North window · " + "X" * 63 + "é"
    )


def test_orientation_changes_the_translated_composed_prefix():
    north = Opening("a", "kitchen", "window", "north")
    east = Opening("b", "kitchen", "window", "east")
    for locale in SHIPPED_OPENING_LOCALES:
        assert opening_composed_collision_key(north, locale) != opening_composed_collision_key(
            east, locale
        )


@pytest.mark.parametrize(
    "locale, explicit",
    [
        ("en", " north window · KITCHEN "),
        ("it", " finestra NORD · Kitchen "),
    ],
)
def test_explicit_name_collides_with_composed_name_in_shipped_locale(locale, explicit):
    rooms = _room(name="Kitchen")
    with pytest.raises(ValueError, match="collides with composed"):
        stage_topology(
            (
                Opening("unnamed", "kitchen", "window", "north"),
                Opening("named", "kitchen", "window", "south", display_name=explicit),
            ),
            rooms=rooms,
        )
    assert locale in SHIPPED_OPENING_LOCALES


def test_live_area_name_does_not_change_staging_collision_result():
    openings = (
        Opening("unnamed", "kitchen", "window", "north"),
        Opening("named", "kitchen", "window", "south", display_name="North window · Kitchen"),
    )
    for current_name in ("Kitchen", "Galley"):
        assert len(stage_topology(openings, rooms=_room(area_name=current_name)).openings) == 2


@pytest.mark.parametrize("locale", SHIPPED_OPENING_LOCALES)
def test_same_translated_prefix_and_stable_room_ref_rejects_in_each_locale(locale):
    first = Opening("a", "kitchen", "window", "north")
    second = Opening("b", "kitchen", "window", "north")
    assert opening_composed_collision_key(first, locale) == opening_composed_collision_key(
        second, locale
    )
    with pytest.raises(ValueError, match="Duplicate composed"):
        stage_topology((first, second), rooms=_room())


@given(
    st.sampled_from(
        ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")
    )
)
@settings(max_examples=8)
def test_property_every_closed_orientation_has_labels_in_both_locales(orientation):
    opening = Opening("a", "kitchen", "window", orientation)
    for locale in SHIPPED_OPENING_LOCALES:
        assert opening_translated_prefix(opening, locale)
        assert opening_composed_collision_key(opening, locale)[1] == "kitchen"
