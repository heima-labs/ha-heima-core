"""Read-only, committed Heima occupancy entities."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers import area_registry, entity_registry

from .v3.adapters.ha.occupancy_entities import (
    OccupancyEntityDefinition,
    OccupancyEntityFeed,
)
from .v3.runtime.room_staging import render_effective_name

DOMAIN = "heima"


class HeimaOccupancyEntity(BinarySensorEntity):
    """A fact-backed occupancy state; missing and unavailable facts stay unavailable."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_should_poll = False
    # HA writes state only for an added entity; a registry-disabled one keeps its
    # entity_id but loses hass, so writes follow the add/remove lifecycle.
    _added = False

    def __init__(self, hass, feed: OccupancyEntityFeed, definition: OccupancyEntityDefinition):
        self.hass = hass
        self._ha = hass  # HA clears self.hass when a disabled entity is not added
        self._feed = feed
        self._definition = definition
        self._attr_unique_id = definition.unique_id
        self._attr_translation_key = "room_occupancy" if definition.room_id else "house_occupancy"
        self._refresh_name()
        self.refresh_fact()

    def _refresh_name(self) -> None:
        definition = self._definition
        if definition.room_id is None:
            return
        name = definition.display_name
        if name is None and definition.ha_area_id is not None:
            area = area_registry.async_get(self._ha).async_get(definition.ha_area_id)
            name = None if area is None else area.name
        self._attr_translation_placeholders = {
            "room_name": render_effective_name(name or definition.room_id)
        }
        self.__dict__.pop("name", None)

    def update_definition(self, definition: OccupancyEntityDefinition) -> None:
        self._definition = definition
        self._refresh_name()
        if self._added:
            registry = entity_registry.async_get(self._ha)
            if registry.async_get(self.entity_id) is not None:
                registry.async_update_entity(self.entity_id, original_name=self.name)
            self.async_write_ha_state()

    def refresh_fact(self) -> None:
        fact = self._feed.facts.get(self.unique_id)
        self._attr_available = fact is not None and fact.how.available
        self._attr_is_on = bool(self._attr_available and fact.value == "present")
        if self._added:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._added = True

    async def async_will_remove_from_hass(self) -> None:
        self._added = False


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Maintain the entity catalog as committed Heima objects change."""
    feed: OccupancyEntityFeed = hass.data["heima_occupancy"]
    entities: dict[str, HeimaOccupancyEntity] = {}

    def on_catalog() -> None:
        removed = entities.keys() - feed.definitions.keys()
        registry = entity_registry.async_get(hass)
        for unique_id in removed:
            entity = entities.pop(unique_id)
            entity_id = registry.async_get_entity_id("binary_sensor", DOMAIN, unique_id)
            if entity_id is not None:
                registry.async_remove(entity_id)
            elif entity.entity_id:
                hass.async_create_task(entity.async_remove())
        added = []
        for unique_id, definition in feed.definitions.items():
            if unique_id in entities:
                entities[unique_id].update_definition(definition)
            else:
                entity = HeimaOccupancyEntity(hass, feed, definition)
                entities[unique_id] = entity
                added.append(entity)
        if added:
            async_add_entities(added)

    def on_fact(unique_id: str) -> None:
        if entity := entities.get(unique_id):
            entity.refresh_fact()

    def on_area_changed(_event) -> None:
        for entity in tuple(entities.values()):
            if entity._definition.display_name is None and entity._definition.ha_area_id:
                entity.update_definition(entity._definition)

    unsubscribers: list[Callable[[], None]] = [
        feed.listen_catalog(on_catalog),
        feed.listen_fact(on_fact),
        hass.bus.async_listen(area_registry.EVENT_AREA_REGISTRY_UPDATED, on_area_changed),
    ]
    hass.data["heima_occupancy_unsubscribe"] = unsubscribers
