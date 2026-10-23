"""A calendar entity that exists only in the isolated V3 HA laboratory."""

from datetime import UTC, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent


class LabCalendar(CalendarEntity):
    _attr_name = "Heima V3 Lab Calendar"
    _attr_unique_id = "heima_v3_lab_calendar"

    def __init__(self):
        self.entity_id = "calendar.heima_v3_lab_calendar"

    @property
    def event(self):
        now = datetime.now(UTC)
        return CalendarEvent(now - timedelta(hours=1), now + timedelta(hours=1), "holiday lab")

    async def async_get_events(self, hass, start_date, end_date):
        now = datetime.now(UTC)
        event = CalendarEvent(now - timedelta(hours=1), now + timedelta(hours=1), "holiday lab")
        return [event] if event.start < end_date and event.end > start_date else []


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    async_add_entities([LabCalendar()])
