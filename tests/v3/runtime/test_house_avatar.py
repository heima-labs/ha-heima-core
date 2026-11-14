"""CA4-189 house avatar state precedence and meteorological season."""

from datetime import date

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.guest_stay import GuestStayValue
from custom_components.heima.v3.runtime.house_avatar import (
    meteorological_season,
    select_avatar_state,
)
from custom_components.heima.v3.runtime.planned_absence import PlannedAbsenceValue

WHEN = "2026-11-14T08:00:00.000000+00:00"
ABSENCE = PlannedAbsenceValue(True, WHEN, "2026-11-20T08:00:00.000000+00:00", False)
GUESTS = GuestStayValue(True, ())


def _fact(fact_type, value, *, available=True):
    return build_house_fact(
        fact_type=fact_type,
        value=value,
        where=Location("casa"),
        when=WHEN,
        source=FactSource("semantic_resolver", "lab", correlation_id="cycle"),
        confidence=1 if available else None,
        available=available,
    ).fact


@pytest.mark.spec("CA4-189/S1")
def test_planned_absence_takes_precedence_over_away():
    facts = {
        "household.planned_absence": _fact("household.planned_absence", ABSENCE),
        "presence": _fact("presence", "away"),
    }
    assert select_avatar_state(facts) == "vacation"


@pytest.mark.spec("CA4-189/S2")
def test_casa_activity_selects_after_absence_ends_and_residents_return():
    ended = PlannedAbsenceValue(False, None, None, False)
    facts = {
        "household.planned_absence": _fact("household.planned_absence", ended),
        "presence": _fact("presence", "home"),
        "activity.working": _fact("activity.working", True),
    }
    assert select_avatar_state(facts) == "working"


@pytest.mark.parametrize(
    ("true_activities", "expected"),
    [
        (("sleeping", "working", "relax"), "sleeping"),
        (("working", "relax"), "working"),
        (("relax",), "relax"),
    ],
)
def test_casa_activities_follow_the_fixed_order(true_activities, expected):
    facts = {
        "activity." + name: _fact("activity." + name, name in true_activities)
        for name in ("sleeping", "working", "relax")
    }
    assert select_avatar_state(facts) == expected


def test_away_takes_precedence_over_guest_and_guest_over_activity():
    guest = _fact("household.guest_stay", GUESTS)
    sleeping = _fact("activity.sleeping", True)
    away = _fact("presence", "away")
    assert (
        select_avatar_state(
            {"presence": away, "household.guest_stay": guest, "activity.sleeping": sleeping}
        )
        == "away"
    )
    assert (
        select_avatar_state({"household.guest_stay": guest, "activity.sleeping": sleeping})
        == "guest"
    )


@pytest.mark.spec("CA4-189/S4")
def test_no_fact_selects_home():
    assert select_avatar_state({}) == "home"
    assert select_avatar_state({"presence": None, "activity.relax": None}) == "home"


@pytest.mark.spec("CA4-189/S5")
def test_unavailable_presence_passes_to_guest_stay():
    facts = {
        "presence": _fact("presence", "away", available=False),
        "household.guest_stay": _fact("household.guest_stay", GUESTS),
    }
    assert select_avatar_state(facts) == "guest"


@pytest.mark.spec("CA4-189/S8")
def test_armed_alarm_while_away_selects_away():
    facts = {
        "presence": _fact("presence", "away"),
        "security.alarm_mode": _fact("security.alarm_mode", "armed_away"),
    }
    assert select_avatar_state(facts) == "away"


@pytest.mark.parametrize(
    ("month", "north", "south"),
    [
        (12, "winter", "summer"),
        (1, "winter", "summer"),
        (2, "winter", "summer"),
        (3, "spring", "autumn"),
        (5, "spring", "autumn"),
        (6, "summer", "winter"),
        (8, "summer", "winter"),
        (9, "autumn", "spring"),
        (11, "autumn", "spring"),
    ],
)
def test_meteorological_season_by_month_and_hemisphere(month, north, south):
    assert meteorological_season(date(2026, month, 15), 45.4) == north
    assert meteorological_season(date(2026, month, 15), -33.9) == south


@pytest.mark.spec("CA4-189/S6")
def test_negative_latitude_in_july_selects_winter():
    assert meteorological_season(date(2026, 7, 1), -0.5) == "winter"
    assert meteorological_season(date(2026, 7, 1), 0.0) == "summer"


@pytest.mark.parametrize(
    ("fact_type", "value"),
    [
        ("household.planned_absence", ABSENCE),
        ("household.guest_stay", GUESTS),
        ("activity.sleeping", True),
    ],
)
def test_unavailable_declaration_or_activity_passes_even_with_a_true_value(fact_type, value):
    # MC/DC: availability alone flips each entry while the value stays true.
    assert select_avatar_state({fact_type: _fact(fact_type, value)}) != "home"
    assert select_avatar_state({fact_type: _fact(fact_type, value, available=False)}) == "home"


def test_inactive_declarations_and_false_activity_pass():
    # MC/DC: `active` alone flips the declaration entries.
    facts = {
        "household.planned_absence": _fact(
            "household.planned_absence", PlannedAbsenceValue(False, None, None, False)
        ),
        "presence": _fact("presence", "home"),
        "household.guest_stay": _fact("household.guest_stay", GuestStayValue(False, ())),
        "activity.sleeping": _fact("activity.sleeping", False),
    }
    assert select_avatar_state(facts) == "home"


_ENTRIES = (
    ("vacation", "household.planned_absence", ABSENCE),
    ("away", "presence", "away"),
    ("guest", "household.guest_stay", GUESTS),
    ("sleeping", "activity.sleeping", True),
    ("working", "activity.working", True),
    ("relax", "activity.relax", True),
)


@settings(derandomize=True, max_examples=200)
@given(
    st.lists(st.sampled_from(_ENTRIES), unique=True, min_size=1),
    st.sampled_from(_ENTRIES),
)
def test_a_lower_entry_never_displaces_a_higher_selection(entries, extra):
    facts = {fact_type: _fact(fact_type, value) for _, fact_type, value in entries}
    selected = select_avatar_state(facts)
    assert selected in {state for state, _, _ in entries}
    states = [state for state, _, _ in _ENTRIES]
    with_extra = select_avatar_state({**facts, extra[1]: _fact(extra[1], extra[2])})
    if states.index(extra[0]) > states.index(selected):
        assert with_extra == selected
    else:
        assert with_extra == extra[0]


@settings(derandomize=True, max_examples=200)
@given(st.dates(), st.floats(min_value=0, max_value=90))
def test_the_south_sees_the_north_season_six_months_later(day, latitude):
    later = date(2001, (day.month + 5) % 12 + 1, 1)
    assert meteorological_season(day, -latitude - 0.001) == meteorological_season(later, latitude)
