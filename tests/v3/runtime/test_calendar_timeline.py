"""Layer-0 calendar normalization and ready/failed timeline views."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.calendar_timeline import (
    CalendarTimeline,
    RawCalendarEvent,
    normalize_calendar_events,
)

ROME = ZoneInfo("Europe/Rome")
NOW = EvidenceInstant("2026-03-29T00:00:00.000000+00:00")


def event(start, end, summary="raw Summary"):
    return RawCalendarEvent(start, end, summary)


def test_timed_and_all_day_events_normalize_to_utc_without_classifying_summary():
    events = (
        event(datetime(2026, 3, 29, 1, 0, tzinfo=ROME), datetime(2026, 3, 29, 3, 0, tzinfo=ROME)),
        event(date(2026, 3, 29), date(2026, 3, 30), "  Holiday Ａ  "),
    )
    windows, diagnostics = normalize_calendar_events("calendar.home", events, ROME)
    assert diagnostics == ()
    assert (windows[0].start, windows[0].end) == (
        "2026-03-29T00:00:00.000000+00:00",
        "2026-03-29T01:00:00.000000+00:00",
    )
    assert (windows[1].start, windows[1].end) == (
        "2026-03-28T23:00:00.000000+00:00",
        "2026-03-29T22:00:00.000000+00:00",
    )
    assert windows[1].summary == "  Holiday Ａ  "


@pytest.mark.parametrize(
    "bad",
    (
        event(datetime(2026, 1, 1), datetime(2026, 1, 2, tzinfo=UTC)),
        event(date(2026, 1, 1), datetime(2026, 1, 2, tzinfo=UTC)),
        event(date(2026, 1, 2), date(2026, 1, 2)),
        event(date(2026, 1, 1), date(2026, 1, 2), 17),
    ),
)
def test_invalid_event_is_discarded_without_poisoning_valid_sibling(bad):
    good = event(date(2026, 1, 3), date(2026, 1, 4))
    windows, diagnostics = normalize_calendar_events("calendar.home", (bad, good), ROME)
    assert len(windows) == 1 and windows[0].summary == "raw Summary"
    assert len(diagnostics) == 1 and diagnostics[0].event_index == 0


def test_ready_empty_failed_and_retry_are_distinct():
    cache = CalendarTimeline(("calendar.home",), ROME)
    assert cache.active_now("calendar.home", NOW).status == "failed"
    cache.replace_success("calendar.home", (), NOW)
    empty = cache.active_now("calendar.home", NOW)
    assert (empty.status, empty.windows, empty.refreshed_at) == ("ready", (), NOW)
    cache.replace_failure("calendar.home")
    failed = cache.active_now("calendar.home", NOW)
    assert (failed.status, failed.windows, failed.refreshed_at) == ("failed", (), NOW)
    cache.replace_success("calendar.home", (), NOW)
    assert cache.active_now("calendar.home", NOW).status == "ready"
    with pytest.raises(ValueError, match="registered"):
        cache.active_now("calendar.other", NOW)


def test_active_half_open_and_future_start_inclusive_horizon():
    cache = CalendarTimeline(("calendar.home",), ROME)
    first = event(
        datetime(2026, 3, 29, 1, tzinfo=ROME), datetime(2026, 3, 29, 3, tzinfo=ROME), "first"
    )
    second = event(
        datetime(2026, 3, 29, 3, tzinfo=ROME), datetime(2026, 3, 29, 4, tzinfo=ROME), "second"
    )
    cache.replace_success("calendar.home", (first, second), NOW)
    assert [item.summary for item in cache.active_now("calendar.home", NOW).windows] == ["first"]
    boundary = EvidenceInstant("2026-03-29T01:00:00.000000+00:00")
    assert [item.summary for item in cache.active_now("calendar.home", boundary).windows] == [
        "second"
    ]
    assert [
        item.summary
        for item in cache.upcoming_starts_within("calendar.home", NOW, Window(3600)).windows
    ] == ["second"]
    assert cache.upcoming_starts_within("calendar.home", NOW, Window(3599)).windows == ()


@settings(max_examples=30)
@given(st.integers(min_value=1, max_value=3600))
def test_property_adjacent_windows_never_overlap_at_the_shared_boundary(seconds):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    middle = start + timedelta(seconds=seconds)
    end = middle + timedelta(seconds=1)
    cache = CalendarTimeline(("calendar.home",), ROME)
    cache.replace_success("calendar.home", (event(start, middle), event(middle, end)), NOW)
    from custom_components.heima.v3.contracts.instants import format_instant

    assert len(cache.active_now("calendar.home", format_instant(middle)).windows) == 1
