"""Read-only Heima projection entities."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers import area_registry, entity_registry
from homeassistant.helpers.entity import EntityCategory

from .v3.adapters.ha.reaction_entities import (
    ReactionAutomationFeed,
    ReactionEntityDefinition,
)
from .v3.runtime.health_projection import HealthProjection
from .v3.runtime.room_staging import render_effective_name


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


class HeimaAutomationEntity(SensorEntity):
    """One current configured Reaction's read-only execution mode."""

    _attr_has_entity_name = True
    _attr_translation_key = "automation_state"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_should_poll = False
    # HA writes state only for an added entity; a registry-disabled one keeps its
    # entity_id but loses hass, so writes follow the add/remove lifecycle.
    _added = False

    def __init__(self, hass, feed: ReactionAutomationFeed, definition: ReactionEntityDefinition):
        self.hass = hass
        self._ha = hass  # HA clears self.hass when a disabled entity is not added
        self._feed = feed
        self._definition = definition
        self._attr_unique_id = definition.unique_id
        self._attr_options = [
            "automatic",
            "trial",
            "awaiting_consent",
            "blocked",
            "invalid",
        ]
        self.update_definition(definition)
        self.refresh_state()

    def update_definition(self, definition: ReactionEntityDefinition) -> None:
        self._definition = definition
        room_name = definition.room_display_name
        if room_name is None and definition.ha_area_id is not None:
            area = area_registry.async_get(self._ha).async_get(definition.ha_area_id)
            room_name = None if area is None else area.name
        room_name = render_effective_name(room_name or definition.room_id)
        locale = getattr(self._ha.config, "language", "en")
        self._attr_translation_placeholders = {
            "reaction_name": self._feed.translated_name(
                definition, locale=locale, subject_name=room_name
            )
        }
        self.__dict__.pop("name", None)
        if self._added:
            registry = entity_registry.async_get(self._ha)
            if registry.async_get(self.entity_id) is not None:
                registry.async_update_entity(self.entity_id, original_name=self.name)
            self.async_write_ha_state()

    def refresh_state(self) -> None:
        value = self._feed.states.get(self.unique_id)
        self._attr_available = value is not None
        self._attr_native_value = value
        if self._added:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._added = True

    async def async_will_remove_from_hass(self) -> None:
        self._added = False


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Publish health from the already-rebuilt process projection."""
    async_add_entities([HeimaHealthEntity(hass.data["heima_health"])])
    feed: ReactionAutomationFeed = hass.data["heima_automation"]
    entities: dict[str, HeimaAutomationEntity] = {}

    def on_catalog() -> None:
        registry = entity_registry.async_get(hass)
        for unique_id in entities.keys() - feed.definitions.keys():
            entities.pop(unique_id)
            entity_id = registry.async_get_entity_id("sensor", "heima", unique_id)
            if entity_id is not None:
                registry.async_remove(entity_id)
        added = []
        for unique_id, definition in feed.definitions.items():
            if unique_id in entities:
                entities[unique_id].update_definition(definition)
            else:
                entity = HeimaAutomationEntity(hass, feed, definition)
                entities[unique_id] = entity
                added.append(entity)
        if added:
            async_add_entities(added)

    def on_state(unique_id: str) -> None:
        if entity := entities.get(unique_id):
            entity.refresh_state()

    def on_area_changed(_event) -> None:
        for entity in tuple(entities.values()):
            if entity._definition.room_display_name is None:
                entity.update_definition(entity._definition)

    hass.data["heima_automation_unsubscribe"] = [
        feed.listen_catalog(on_catalog),
        feed.listen_state(on_state),
        hass.bus.async_listen(area_registry.EVENT_AREA_REGISTRY_UPDATED, on_area_changed),
    ]
