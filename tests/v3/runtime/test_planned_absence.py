"""Planned absence coalesces frozen matching intervals and active declarations."""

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
from custom_components.heima.v3.runtime.guest_stay import HouseholdDeclaration
from custom_components.heima.v3.runtime.planned_absence import (
    PlannedAbsenceValue,
    evaluate_planned_absence,
)
from custom_components.heima.v3.runtime.room_staging import Room
from tests.v3.support.room_builders import stage_test_rooms

NOW = datetime(2026, 10, 23, 12, tzinfo=UTC)
WHEN = format_instant(NOW)


@pytest.mark.parametrize(
    "value",
    [
        (1, None, None, False),
        (False, "tomorrow", None, False),
        (False, None, "tomorrow", False),
        (False, None, None, 0),
    ],
)
def test_planned_absence_closed_schema_rejects_wrong_field_types(value):
    with pytest.raises((TypeError, ValueError)):
        PlannedAbsenceValue(*value)


def _staged(*, source=True):
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    sources = (
        (
            DeclaredContextCalendarSource(
                "household.planned_absence", ("calendar.home",), ("vacanza",)
            ),
        )
        if source
        else ()
    )
    return stage_declared_context(
        sources, GuestStayDefaults(()), rooms=rooms, ha_calendar_ids=frozenset({"calendar.home"})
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


def _panel(start=NOW - timedelta(hours=1), end=NOW + timedelta(days=1)):
    return HouseholdDeclaration(
        "absence-1",
        "household.planned_absence",
        format_instant(start),
        format_instant(end),
        (),
        "resident-1",
        0,
    )


def test_active_calendar_coalesces_duplicate_and_adjacent_intervals():
    staged = _staged()
    first = RawCalendarEvent(NOW - timedelta(hours=1), NOW + timedelta(hours=1), "vacanza")
    second = RawCalendarEvent(NOW + timedelta(hours=1), NOW + timedelta(days=2), "vacanza")
    result = evaluate_planned_absence(staged, _view(staged, events=(first, first, second)), ())
    assert result.value == PlannedAbsenceValue(
        True,
        format_instant(NOW - timedelta(hours=1)),
        format_instant(NOW + timedelta(days=2)),
        False,
    )


def test_upcoming_only_and_different_category_do_not_activate_or_cancel():
    staged = _staged()
    upcoming = RawCalendarEvent(NOW + timedelta(hours=1), NOW + timedelta(hours=2), "vacanza")
    inactive = evaluate_planned_absence(staged, _view(staged, events=(upcoming,)), ())
    assert inactive.value == PlannedAbsenceValue(False, None, None, False)
    active = RawCalendarEvent(NOW - timedelta(hours=1), NOW + timedelta(hours=1), "vacanza")
    other = RawCalendarEvent(NOW - timedelta(minutes=1), NOW + timedelta(minutes=1), "ospiti")
    result = evaluate_planned_absence(staged, _view(staged, events=(active, other)), ())
    assert result.value.active is True


def test_failed_calendar_overrides_even_active_panel():
    staged = _staged()
    result = evaluate_planned_absence(staged, _view(staged, failed=True), (_panel(),))
    assert not result.available and result.value is None


def test_active_interval_beyond_horizon_is_capped_with_explicit_flag():
    staged = _staged()
    long = RawCalendarEvent(NOW - timedelta(days=1), NOW + timedelta(days=20), "vacanza")
    result = evaluate_planned_absence(staged, _view(staged, events=(long,)), ())
    assert result.value == PlannedAbsenceValue(
        True,
        format_instant(NOW - timedelta(days=1)),
        format_instant(NOW + timedelta(days=14)),
        True,
    )


def test_no_calendar_source_uses_current_panel_declaration():
    staged = _staged(source=False)
    result = evaluate_planned_absence(staged, _view(staged), (_panel(),))
    assert result.value == PlannedAbsenceValue(
        True,
        format_instant(NOW - timedelta(hours=1)),
        format_instant(NOW + timedelta(days=1)),
        False,
    )


@settings(max_examples=12)
@given(st.integers(min_value=1, max_value=10))
def test_property_future_only_window_never_sets_active(days):
    staged = _staged()
    future = RawCalendarEvent(
        NOW + timedelta(days=days), NOW + timedelta(days=days, hours=1), "vacanza"
    )
    result = evaluate_planned_absence(staged, _view(staged, events=(future,)), ())
    assert result.value == PlannedAbsenceValue(False, None, None, False)
