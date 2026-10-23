"""Calendar views freeze bounded cache reads at one cycle intake barrier."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.calendar_views import CalendarViewRequirement
from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline, RawCalendarEvent
from custom_components.heima.v3.runtime.frozen_calendar_view import freeze_calendar_view

NOW = datetime(2026, 10, 23, 12, tzinfo=UTC)
WHEN = format_instant(NOW)


def _timeline():
    return CalendarTimeline(("calendar.home",), ZoneInfo("UTC"))


def _requirements():
    return (
        CalendarViewRequirement("guest", "calendar.home", Window(3600)),
        CalendarViewRequirement("absence", "calendar.home", Window(14 * 86400)),
    )


def test_freeze_preserves_active_and_upcoming_across_later_cache_refresh():
    timeline = _timeline()
    timeline.replace_success(
        "calendar.home",
        (
            RawCalendarEvent(NOW - timedelta(minutes=1), NOW + timedelta(minutes=1), "visitors"),
            RawCalendarEvent(NOW + timedelta(days=2), NOW + timedelta(days=3), "trip"),
        ),
        WHEN,
    )
    barrier = CycleInputBarrier(1, WHEN, 0)
    frozen = freeze_calendar_view(barrier, _requirements(), timeline)
    assert frozen.barrier is barrier
    assert [window.summary for window in frozen.active("guest").windows] == ["visitors"]
    assert frozen.upcoming("guest").windows == ()
    assert [window.summary for window in frozen.upcoming("absence").windows] == ["trip"]
    timeline.replace_failure("calendar.home")
    assert frozen.active("guest").status == "ready"
    failed = freeze_calendar_view(CycleInputBarrier(2, WHEN, 0), _requirements(), timeline)
    assert failed.active("guest").status == "failed"
    assert failed.upcoming("absence").status == "failed"
    assert failed.fingerprint != frozen.fingerprint
    with pytest.raises(ValueError, match="not staged"):
        frozen.active("other")


def test_rejects_duplicate_requirement_id():
    requirement = _requirements()[0]
    timeline = _timeline()
    timeline.replace_failure("calendar.home")
    with pytest.raises(ValueError, match="Duplicate"):
        freeze_calendar_view(CycleInputBarrier(1, WHEN, 0), (requirement, requirement), timeline)


def test_freeze_waits_for_initial_refresh_attempt_but_keeps_initial_failure():
    timeline = _timeline()
    with pytest.raises(RuntimeError, match="initial refresh"):
        freeze_calendar_view(CycleInputBarrier(1, WHEN, 0), _requirements(), timeline)
    timeline.replace_failure("calendar.home")
    frozen = freeze_calendar_view(CycleInputBarrier(1, WHEN, 0), _requirements(), timeline)
    assert frozen.active("guest").status == "failed"
    assert frozen.upcoming("absence").status == "failed"


@settings(max_examples=12)
@given(st.booleans())
def test_property_requirement_order_does_not_change_fingerprint(reverse):
    timeline = _timeline()
    timeline.replace_failure("calendar.home")
    requirements = _requirements()
    barrier = CycleInputBarrier(1, WHEN, 0)
    first = freeze_calendar_view(barrier, requirements, timeline)
    second = freeze_calendar_view(
        barrier, tuple(reversed(requirements)) if reverse else requirements, timeline
    )
    assert first.fingerprint == second.fingerprint
