"""Declared-context calendars stage as separate single-category sources."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.calendar_views import CalendarViewRequirement
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    declared_context_value_contracts,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms


def _rooms():
    return stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})


def test_household_core_claims_have_distinct_closed_structured_schemas():
    contracts = declared_context_value_contracts()
    house = Location("casa")
    assert contracts[("household.guest_stay", house)] == FactValueContract(
        "structured", schema_id="household.guest_stay.v1"
    )
    assert contracts[("household.planned_absence", house)] == FactValueContract(
        "structured", schema_id="household.planned_absence.v1"
    )
    with pytest.raises(TypeError):
        contracts[("household.guest_stay", house)] = FactValueContract("boolean")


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
    requirements = {item.requirement_id: item for item in staged.calendar_requirements}
    assert len(requirements) == 2
    assert {item.upcoming_horizon.seconds for item in requirements.values()} == {3600, 1209600}
    assert {item.entity_id for item in requirements.values()} == {"calendar.home"}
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


def test_calendar_view_requirement_rejects_unbounded_or_wrong_entity():
    with pytest.raises(ValueError, match="canonical calendar"):
        CalendarViewRequirement("id", "sensor.other", Window(3600))
    with pytest.raises(TypeError, match="positive bounded"):
        CalendarViewRequirement("id", "calendar.home", None)


@settings(max_examples=15)
@given(st.sets(st.text(alphabet="abc", min_size=1, max_size=3), min_size=1, max_size=5))
def test_property_canonical_calendar_inventory_is_preserved(ids):
    calendars = tuple(sorted(f"calendar.{item}" for item in ids))
    source = _source(calendars=calendars)
    staged = _stage(source, calendars=frozenset(calendars))
    assert staged.sources[0].calendar_entity_ids == calendars
