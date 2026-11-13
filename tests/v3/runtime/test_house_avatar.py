"""CA4-189 house avatar state and season selection."""

from datetime import date

import pytest

from custom_components.heima.v3.runtime.house_avatar import (
    meteorological_season,
    select_avatar_state,
)


@pytest.mark.spec("CA4-189/S1")
def test_vacation_takes_precedence_over_away():
    """Resident, planned absence active, residents absent: vacation (precedence over away)."""
    state = select_avatar_state(
        vacation_active=True,
        casa_presence_absent=True,
        guest_active=False,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "vacation"


@pytest.mark.spec("CA4-189/S2")
def test_activity_selected_after_presence_and_guest():
    """Resident, absence ended, residents home, casa activity.working true: working."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=False,
        activity_sleeping=False,
        activity_working=True,
        activity_relax=False,
    )
    assert state == "working"


@pytest.mark.spec("CA4-189/S4")
def test_home_when_no_other_fact_available():
    """No tracked resident, no declaration, no activity claim: home for every viewer."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=False,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "home"


@pytest.mark.spec("CA4-189/S5")
def test_guest_when_presence_unavailable():
    """Casa presence unavailable, guest stay active: guest (unavailable fact passes to next)."""
    # In the implementation, casa_presence_absent=False when unavailable (falls through),
    # so guest_active takes precedence over sleeping/working/relax.
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=True,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "guest"


@pytest.mark.spec("CA4-189/S6")
def test_southern_hemisphere_shifts_season_by_six_months():
    """HA latitude negative, local date in July: winter images (instead of summer)."""
    # July is month 7, normally summer (Jun-Aug). Southern hemisphere shifts by 6 months.
    season = meteorological_season(date(2026, 7, 15), ha_latitude=-33.87)
    assert season == "winter"


def test_spring_in_northern_hemisphere():
    """March–May in Northern hemisphere: spring."""
    for month in (3, 4, 5):
        season = meteorological_season(date(2026, month, 15), ha_latitude=40.0)
        assert season == "spring", f"Month {month} should be spring"


def test_summer_in_northern_hemisphere():
    """June–August in Northern hemisphere: summer."""
    for month in (6, 7, 8):
        season = meteorological_season(date(2026, month, 15), ha_latitude=40.0)
        assert season == "summer", f"Month {month} should be summer"


def test_autumn_in_northern_hemisphere():
    """September–November in Northern hemisphere: autumn."""
    for month in (9, 10, 11):
        season = meteorological_season(date(2026, month, 15), ha_latitude=40.0)
        assert season == "autumn", f"Month {month} should be autumn"


def test_winter_in_northern_hemisphere():
    """December, January, February in Northern hemisphere: winter."""
    for month in (12, 1, 2):
        season = meteorological_season(date(2026, month, 15 if month != 12 else 15), ha_latitude=40.0)
        assert season == "winter", f"Month {month} should be winter"


def test_season_without_latitude():
    """When ha_latitude is None, use base meteorological season (no hemisphere shift)."""
    season = meteorological_season(date(2026, 7, 15), ha_latitude=None)
    assert season == "summer"


@pytest.mark.spec("CA4-189/S1")
def test_state_precedence_vacation_over_away():
    """vacation > away: both true, vacation wins."""
    state = select_avatar_state(
        vacation_active=True,
        casa_presence_absent=True,
        guest_active=False,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "vacation"


@pytest.mark.spec("CA4-189/S2")
def test_state_precedence_away_over_guest():
    """away > guest: both true, away wins."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=True,
        guest_active=True,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "away"


def test_state_precedence_guest_over_sleeping():
    """guest > sleeping: both true, guest wins."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=True,
        activity_sleeping=True,
        activity_working=False,
        activity_relax=False,
    )
    assert state == "guest"


def test_state_precedence_sleeping_over_working():
    """sleeping > working: both true, sleeping wins."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=False,
        activity_sleeping=True,
        activity_working=True,
        activity_relax=False,
    )
    assert state == "sleeping"


def test_state_precedence_working_over_relax():
    """working > relax: both true, working wins."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=False,
        activity_sleeping=False,
        activity_working=True,
        activity_relax=True,
    )
    assert state == "working"


def test_state_precedence_relax_over_home():
    """relax > home: relax true, home is default, relax wins."""
    state = select_avatar_state(
        vacation_active=False,
        casa_presence_absent=False,
        guest_active=False,
        activity_sleeping=False,
        activity_working=False,
        activity_relax=True,
    )
    assert state == "relax"
