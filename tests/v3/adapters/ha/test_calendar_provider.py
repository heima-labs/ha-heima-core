"""HA calendar service response is normalized before the Sensor cycle."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.calendar_provider import HACalendarProvider
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline

NOW = EvidenceInstant("2026-10-23T12:00:00.000000+00:00")
END = EvidenceInstant("2026-10-24T12:00:00.000000+00:00")


class Services:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def async_call(self, domain, service, data, *, blocking, return_response):
        self.calls.append((domain, service, data, blocking, return_response))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def timeline():
    return CalendarTimeline(("calendar.home",), ZoneInfo("Europe/Rome"))


@pytest.mark.asyncio
async def test_success_normalizes_service_date_and_timed_events():
    services = Services(
        {
            "calendar.home": {
                "events": [
                    {"start": "2026-10-23", "end": "2026-10-24", "summary": "Giorno"},
                    {
                        "start": "2026-10-23T11:00:00+00:00",
                        "end": "2026-10-23T13:00:00+00:00",
                        "summary": "Lunch",
                    },
                ]
            }
        }
    )
    cache = timeline()
    assert await HACalendarProvider(services, cache).refresh("calendar.home", NOW, END) == ()
    assert services.calls == [
        (
            "calendar",
            "get_events",
            {"entity_id": "calendar.home", "start_date_time": NOW, "end_date_time": END},
            True,
            True,
        )
    ]
    read = cache.active_now("calendar.home", NOW)
    assert read.status == "ready"
    assert tuple(window.summary for window in read.windows) == ("Giorno", "Lunch")
    assert read.windows[0].start == "2026-10-22T22:00:00.000000+00:00"


@pytest.mark.asyncio
async def test_bad_event_is_diagnostic_but_valid_sibling_survives():
    services = Services(
        {
            "calendar.home": {
                "events": [
                    {"start": "nonsense", "end": "2026-10-24", "summary": "bad"},
                    {
                        "start": "2026-10-23T11:00:00Z",
                        "end": "2026-10-23T13:00:00Z",
                        "summary": "ok",
                    },
                ]
            }
        }
    )
    cache = timeline()
    result = await HACalendarProvider(services, cache).refresh("calendar.home", NOW, END)
    assert tuple(item.reason for item in result) == ("invalid_boundary",)
    assert tuple(item.summary for item in cache.active_now("calendar.home", NOW).windows) == ("ok",)


@pytest.mark.asyncio
@pytest.mark.parametrize("response", [None, {}, {"calendar.home": {}}, RuntimeError("offline")])
async def test_provider_or_response_failure_clears_old_snapshot(response):
    cache = timeline()
    services = Services({"calendar.home": {"events": []}})
    provider = HACalendarProvider(services, cache)
    assert await provider.refresh("calendar.home", NOW, END) == ()
    assert cache.active_now("calendar.home", NOW).status == "ready"
    services.response = response
    assert await provider.refresh("calendar.home", NOW, END) is None
    assert cache.active_now("calendar.home", NOW).status == "failed"


@pytest.mark.asyncio
async def test_invalid_request_never_calls_provider():
    services = Services({"calendar.home": {"events": []}})
    provider = HACalendarProvider(services, timeline())
    with pytest.raises(ValueError, match="positive"):
        await provider.refresh("calendar.home", NOW, NOW)
    with pytest.raises(ValueError, match="registered"):
        await provider.refresh("calendar.other", NOW, END)
    assert services.calls == []


@pytest.mark.asyncio
@settings(max_examples=12)
@given(st.integers(min_value=1, max_value=28))
async def test_property_all_day_end_is_exclusive_in_local_civil_days(days):
    start = datetime(2026, 10, 23, tzinfo=UTC).date()
    end = start.fromordinal(start.toordinal() + days)
    services = Services(
        {
            "calendar.home": {
                "events": [{"start": start.isoformat(), "end": end.isoformat(), "summary": "away"}]
            }
        }
    )
    cache = timeline()
    assert await HACalendarProvider(services, cache).refresh("calendar.home", NOW, END) == ()
    window = cache.active_now("calendar.home", NOW).windows[0]
    assert window.end == datetime.combine(
        end, datetime.min.time(), ZoneInfo("Europe/Rome")
    ).astimezone(UTC).isoformat(timespec="microseconds")
