"""Calendar prefetch and boundary refresh decisions."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.timing import CalendarWindow, Window
from custom_components.heima.v3.runtime.calendar_refresh_plan import plan_calendar_refresh
from custom_components.heima.v3.runtime.calendar_timeline import CalendarWindowRead

NOW = EvidenceInstant("2026-10-23T12:00:00.000000+00:00")


def window(start_seconds, end_seconds):
    at = datetime(2026, 10, 23, 12, tzinfo=UTC)
    return CalendarWindow(
        format_instant(at + timedelta(seconds=start_seconds)),
        format_instant(at + timedelta(seconds=end_seconds)),
        "event",
        "calendar.home",
    )


def test_zero_horizon_sensor_prefetches_and_refreshes_before_known_boundary():
    snapshot = CalendarWindowRead("ready", (window(600, 1200),), NOW)
    plan = plan_calendar_refresh(snapshot, NOW, None)
    assert plan.query_end == "2026-10-23T13:00:00.000000+00:00"
    assert plan.next_due == "2026-10-23T12:09:59.000000+00:00"


def test_near_boundary_refreshes_at_boundary_without_hot_loop():
    snapshot = CalendarWindowRead("ready", (window(0.5, 20),), NOW)
    assert plan_calendar_refresh(snapshot, NOW, None).next_due == window(0.5, 20).start
    just_before = EvidenceInstant("2026-10-23T12:00:00.500000+00:00")
    assert plan_calendar_refresh(snapshot, just_before, None).next_due == window(19, 20).start


def test_failed_snapshot_retries_without_reusing_old_boundaries():
    snapshot = CalendarWindowRead("failed", (), NOW)
    plan = plan_calendar_refresh(snapshot, NOW, Window(7200))
    assert plan.query_end == "2026-10-23T14:00:00.000000+00:00"
    assert plan.next_due == "2026-10-23T12:01:00.000000+00:00"


def test_ready_empty_refreshes_before_prefetch_expiry():
    plan = plan_calendar_refresh(CalendarWindowRead("ready", (), NOW), NOW, None)
    assert plan.next_due == "2026-10-23T12:59:59.000000+00:00"


@pytest.mark.parametrize("bad", ["bad", 1, object()])
def test_invalid_horizon_rejected(bad):
    with pytest.raises(TypeError, match="horizon"):
        plan_calendar_refresh(CalendarWindowRead("ready", (), NOW), NOW, bad)


@settings(max_examples=20)
@given(st.integers(min_value=2, max_value=3500))
def test_property_future_boundary_is_scheduled_before_start(seconds):
    snapshot = CalendarWindowRead("ready", (window(seconds, seconds + 60),), NOW)
    plan = plan_calendar_refresh(snapshot, NOW, None)
    assert plan.next_due == window(seconds - 1, seconds + 60).start
