"""Freeze ready Layer-0 calendar inputs before Sensor evaluation."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.calendar_sensor_view import (
    freeze_calendar_sensor_inputs,
)
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline, RawCalendarEvent
from custom_components.heima.v3.runtime.read_binding_inventory import (
    CalendarWindowReadBinding,
    StagedSensorRead,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.sensor_input_staging import calendar as _calendar

NOW = EvidenceInstant("2026-10-23T12:00:00.000000+00:00")


def timeline():
    return CalendarTimeline(("calendar.home",), ZoneInfo("Europe/Rome"))


def active():
    return RawCalendarEvent(
        datetime(2026, 10, 23, 11, tzinfo=UTC),
        datetime(2026, 10, 23, 13, tzinfo=UTC),
        "holiday lunch",
    )


def test_failed_and_ready_empty_calendar_remain_distinct():
    cache = timeline()
    failed = freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW)
    assert failed.read("calendar.home") is None
    cache.replace_success("calendar.home", (), NOW)
    ready = freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW)
    assert ready.read("calendar.home").value == ()


def test_frozen_cycle_view_cannot_see_later_provider_refresh():
    cache = timeline()
    cache.replace_success("calendar.home", (active(),), NOW)
    view = freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW)
    assert len(view.read("calendar.home").value) == 1
    cache.replace_failure("calendar.home")
    assert len(view.read("calendar.home").value) == 1
    assert (
        freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW).read("calendar.home") is None
    )


def test_undeclared_calendar_cannot_be_read():
    view = freeze_calendar_sensor_inputs(timeline(), (), NOW)
    with pytest.raises(ValueError, match="declared"):
        view.read("calendar.home")
    with pytest.raises(ValueError, match="registered"):
        freeze_calendar_sensor_inputs(timeline(), ("calendar.other",), NOW)


def test_frozen_calendar_view_feeds_sensor_reader_without_ha_state_lookup():
    cache = timeline()
    cache.replace_success("calendar.home", (active(),), NOW)
    view = freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW)
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("holiday", CalendarWindowReadBinding("calendar.home")), _calendar()
        ),
        Location("casa"),
        "lab.holiday",
    )

    class NoStateLookup:
        def get(self, _entity_id):
            raise AssertionError("calendar Sensor must read the frozen timeline view")

    reader = HASensorReader(NoStateLookup(), calendar_active_now=view.read)
    assert reader.assess(sensor, NOW).value == "holiday"
    cache.replace_failure("calendar.home")
    assert reader.assess(sensor, NOW).value == "holiday"


@settings(max_examples=20)
@given(st.integers(min_value=0, max_value=12))
def test_property_frozen_active_count_does_not_change_after_refresh(count):
    cache = timeline()
    cache.replace_success("calendar.home", tuple(active() for _ in range(count)), NOW)
    view = freeze_calendar_sensor_inputs(cache, ("calendar.home",), NOW)
    cache.replace_success("calendar.home", (), NOW)
    assert len(view.read("calendar.home").value) == count
