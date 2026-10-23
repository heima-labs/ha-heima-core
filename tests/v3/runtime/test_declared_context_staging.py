"""Declared-context calendars stage as separate single-category sources."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms


def _rooms():
    return stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})


def _source(fact="household.guest_stay", calendars=("calendar.home",), keywords=("ospiti",)):
    return DeclaredContextCalendarSource(fact, calendars, keywords)


def _stage(
    *sources, defaults=GuestStayDefaults(("living",)), calendars=frozenset({"calendar.home"})
):
    return stage_declared_context(
        tuple(sources), defaults, rooms=_rooms(), ha_calendar_ids=calendars
    )


def test_separate_categories_can_match_one_calendar_event():
    guest = _source()
    absence = _source("household.planned_absence", keywords=("vacanza",))
    staged = _stage(guest, absence)
    assert staged.classifiers[guest.fact_type].classify(("ospiti in vacanza",)) == "guest_stay"
    assert (
        staged.classifiers[absence.fact_type].classify(("ospiti in vacanza",)) == "planned_absence"
    )
    assert staged.defaults.guest_room_ids == ("living",)
    with pytest.raises(TypeError):
        staged.by_fact_type["extra"] = guest


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"calendars": ()}, "nonempty calendar"),
        ({"calendars": ("calendar.home", "calendar.home")}, "canonical unique"),
        ({"calendars": ("sensor.wrong",)}, "canonical calendar"),
        ({"keywords": ()}, "nonempty keywords"),
        ({"keywords": (" ",)}, "nonempty after normalization"),
    ],
)
def test_rejects_invalid_source_configuration(changes, message):
    with pytest.raises(ValueError, match=message):
        _source(**changes)


def test_rejects_missing_calendar_room_and_duplicate_fact_source():
    with pytest.raises(ValueError, match="unknown HA calendar"):
        _stage(_source(calendars=("calendar.missing",)))
    with pytest.raises(ValueError, match="unknown Room"):
        _stage(defaults=GuestStayDefaults(("missing",)))
    with pytest.raises(ValueError, match="Duplicate declared-context"):
        _stage(_source(), _source())


@settings(max_examples=15)
@given(st.sets(st.text(alphabet="abc", min_size=1, max_size=3), min_size=1, max_size=5))
def test_property_canonical_calendar_inventory_is_preserved(ids):
    calendars = tuple(sorted(f"calendar.{item}" for item in ids))
    source = _source(calendars=calendars)
    staged = _stage(source, calendars=frozenset(calendars))
    assert staged.sources[0].calendar_entity_ids == calendars
