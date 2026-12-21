"""Guest-stay decisions combine frozen calendar windows and panel declarations."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline, RawCalendarEvent
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.frozen_calendar_view import freeze_calendar_view
from custom_components.heima.v3.runtime.guest_stay import (
    GuestStayValue,
    HouseholdDeclaration,
    evaluate_guest_stay,
)
from custom_components.heima.v3.runtime.room_staging import Room
from tests.v3.support.room_builders import stage_test_rooms

NOW = datetime(2026, 10, 23, 12, tzinfo=UTC)
WHEN = format_instant(NOW)


@pytest.mark.parametrize(
    "value",
    [
        (1, ("living",)),
        (True, ["living"]),
        (True, ("living", "living")),
        (True, ("living", "bedroom")),
    ],
)
def test_guest_stay_closed_schema_rejects_wrong_field_types_or_order(value):
    with pytest.raises((TypeError, ValueError)):
        GuestStayValue(*value)


def _staged(*, defaults=("living",), source=True):
    rooms = stage_test_rooms(
        (Room("living", "living", "Living", 0), Room("bedroom", "bedroom", "Bedroom", 1)),
        ha_area_names={},
    )
    sources = (
        (DeclaredContextCalendarSource("household.guest_stay", ("calendar.home",), ("ospiti",)),)
        if source
        else ()
    )
    return stage_declared_context(
        sources,
        GuestStayDefaults(defaults),
        rooms=rooms,
        ha_calendar_ids=frozenset({"calendar.home"}),
    )


def _view(staged, *, events=(), failed=False):
    timeline = CalendarTimeline(("calendar.home",), ZoneInfo("UTC"))
    if failed:
        timeline.replace_failure("calendar.home")
    else:
        timeline.replace_success("calendar.home", events, WHEN)
    return freeze_calendar_view(
        CycleInputBarrier(1, WHEN, 0), staged.calendar_requirements, timeline
    )


def _panel(*, start=NOW - timedelta(hours=1), end=None, rooms=("living",)):
    return HouseholdDeclaration(
        "stay-1",
        "household.guest_stay",
        format_instant(start),
        None if end is None else format_instant(end),
        rooms,
        "resident-1",
        1,
    )


def test_matching_active_calendar_activates_defaults_and_upcoming_does_not():
    staged = _staged()
    active = RawCalendarEvent(NOW - timedelta(minutes=1), NOW + timedelta(minutes=1), "ospiti")
    upcoming = RawCalendarEvent(NOW + timedelta(minutes=2), NOW + timedelta(minutes=30), "ospiti")
    result = evaluate_guest_stay(staged, _view(staged, events=(active, upcoming)), ())
    assert result.available and result.value == GuestStayValue(True, ("living",))
    inactive = evaluate_guest_stay(staged, _view(staged, events=(upcoming,)), ())
    assert inactive.value == GuestStayValue(False, ())


def test_failed_calendar_needs_active_panel_to_establish_stay():
    staged = _staged()
    failed = _view(staged, failed=True)
    assert evaluate_guest_stay(staged, failed, ()).available is False
    assert evaluate_guest_stay(staged, failed, (_panel(end=NOW),)).available is False
    active = evaluate_guest_stay(staged, failed, (_panel(rooms=("living", "removed")),))
    assert active.value == GuestStayValue(True, ("living",))


def test_calendar_match_with_empty_default_rooms_is_still_active():
    staged = _staged(defaults=())
    active = RawCalendarEvent(NOW - timedelta(minutes=1), NOW + timedelta(minutes=1), "ospiti")
    assert evaluate_guest_stay(staged, _view(staged, events=(active,)), ()).value == GuestStayValue(
        True, ()
    )


def test_calendar_and_panel_sources_union_guest_rooms_in_canonical_order():
    staged = _staged()
    active = RawCalendarEvent(NOW - timedelta(minutes=1), NOW + timedelta(minutes=1), "ospiti")
    result = evaluate_guest_stay(
        staged, _view(staged, events=(active,)), (_panel(rooms=("bedroom",)),)
    )
    assert result.value == GuestStayValue(True, ("bedroom", "living"))


def test_no_calendar_source_uses_panel_and_closed_declaration_is_inactive():
    staged = _staged(source=False)
    view = _view(staged)
    assert evaluate_guest_stay(staged, view, ()).value == GuestStayValue(False, ())
    assert evaluate_guest_stay(staged, view, (_panel(),)).value == GuestStayValue(True, ("living",))
    assert evaluate_guest_stay(staged, view, (_panel(end=NOW),)).value == GuestStayValue(False, ())


def test_declaration_rejects_invalid_bounds_and_shape():
    with pytest.raises(ValueError, match="needs an end"):
        HouseholdDeclaration("away", "household.planned_absence", WHEN, None, (), "actor", 0)
    with pytest.raises(ValueError, match="follow start"):
        _panel(start=NOW, end=NOW)
    with pytest.raises(ValueError, match="canonical unique"):
        _panel(rooms=("living", "living"))


@settings(max_examples=12)
@given(st.booleans())
def test_property_failed_calendar_availability_depends_on_panel(active_panel):
    staged = _staged()
    panel = (_panel(),) if active_panel else ()
    result = evaluate_guest_stay(staged, _view(staged, failed=True), panel)
    assert result.available is active_panel
