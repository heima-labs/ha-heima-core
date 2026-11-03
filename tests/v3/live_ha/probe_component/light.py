"""A light whose device confirms commands after a configurable delay (I5c lab only).

HA core keeps a service call's context on the entity for CONTEXT_RECENT_TIME (5 s); a later
state write gets a fresh context with no user and no parent, as a slow real device would.
`heima_v3_lab.device_update` changes the state with no service call, like a wall switch.
`heima_v3_lab.suppress_light_call_events` hides `light` call_service events from every listener,
so a Heima call is not observed and the CA4-173 self-check fails.
"""

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import EventBus, SupportsResponse, callback
from homeassistant.helpers.event import async_call_later


class LabDeviceLight(LightEntity):
    _attr_name = "Heima V3 lab device"
    _attr_unique_id = "heima_v3_lab_device"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_should_poll = False

    def __init__(self):
        self.entity_id = "light.heima_v3_lab_device"
        self._attr_is_on = False
        self._attr_brightness = 255
        self.delay = 0.0
        self.received = []

    def _confirm(self, on, brightness=None):
        self.received.append({"on": on, "brightness": brightness})

        @callback
        def write(_now=None):
            self._attr_is_on = on
            if brightness is not None:
                self._attr_brightness = brightness
            self.async_write_ha_state()

        if self.delay:
            async_call_later(self.hass, self.delay, write)
        else:
            write()

    async def async_turn_on(self, **kwargs):
        self._confirm(True, kwargs.get(ATTR_BRIGHTNESS))

    async def async_turn_off(self, **kwargs):
        self._confirm(False)

    @callback
    def device_update(self, on):
        # A device-originated report: no service call, so no inherited context.
        self._context = None
        self._context_set = None
        self._attr_is_on = on
        self.async_write_ha_state()


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    light = LabDeviceLight()
    async_add_entities([light])

    @callback
    def set_delay(call):
        light.delay = float(call.data["seconds"])

    @callback
    def device_update(call):
        light.device_update(bool(call.data["on"]))

    @callback
    def received(call):
        return {"received": list(light.received)}

    suppressed = {"light": False}
    fire = EventBus.async_fire_internal

    def filtered(bus, event_type, *args, **kwargs):
        data = args[0] if args else kwargs.get("event_data")
        if suppressed["light"] and event_type == "call_service" and data["domain"] == "light":
            return None
        return fire(bus, event_type, *args, **kwargs)

    EventBus.async_fire_internal = filtered

    @callback
    def suppress(call):
        suppressed["light"] = bool(call.data["on"])

    hass.services.async_register("heima_v3_lab", "suppress_light_call_events", suppress)
    hass.services.async_register("heima_v3_lab", "set_confirmation_delay", set_delay)
    hass.services.async_register("heima_v3_lab", "device_update", device_update)
    hass.services.async_register(
        "heima_v3_lab", "received_commands", received, supports_response=SupportsResponse.ONLY
    )
