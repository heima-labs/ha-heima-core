"""Read-only Heima projection entities."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .v3.runtime.health_projection import HealthProjection


class HeimaHealthEntity(SensorEntity):
    """Expose the current Layer-0 health projection."""

    _attr_unique_id = "heima_v3_health"
    _attr_translation_key = "health"
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_should_poll = False

    def __init__(self, projection: HealthProjection) -> None:
        self._attr_options = ["ok", "degraded", "error"]
        self._projection = projection
        self._unsubscribe = None
        self._on_change()

    def _on_change(self) -> None:
        self._attr_available = self._projection.state is not None
        self._attr_native_value = self._projection.state
        if self.entity_id:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._unsubscribe = self._projection.listen(self._on_change)

    async def async_will_remove_from_hass(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Publish health from the already-rebuilt process projection."""
    async_add_entities([HeimaHealthEntity(hass.data["heima_health"])])
