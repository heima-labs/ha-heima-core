"""Heima entity platforms write HA state only while the entity is added.

The V3 test environment has no Home Assistant package, so this installs a minimal
stand-in for the HA contract that matters here: a registry-disabled entity gets an
`entity_id`, then `add_to_platform_abort()` clears `hass`, and any state write raises.
That is how a default-disabled automation-state sensor broke active-cycle installation
in the isolated lab.
"""

import importlib
import json
import sys
from enum import Enum
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.occupancy_entities import (
    OccupancyEntityDefinition,
)
from custom_components.heima.v3.adapters.ha.reaction_entities import (
    ReactionEntityDefinition,
)


class _Entity:
    hass = None
    entity_id = None
    _attr_translation_placeholders: dict[str, str] = {}

    @property
    def unique_id(self):
        return self._attr_unique_id

    @property
    def name(self):
        return "{reaction_name}".format(**self._attr_translation_placeholders)

    def add_to_platform_abort(self):
        self.hass = None

    def async_write_ha_state(self):
        if self.hass is None:
            raise RuntimeError(f"Attribute hass is None for {self}")
        self.written = getattr(self, "written", 0) + 1


@pytest.fixture
def platforms(monkeypatch):
    modules = {
        "homeassistant": ModuleType("homeassistant"),
        "homeassistant.components": ModuleType("homeassistant.components"),
        "homeassistant.components.sensor": ModuleType("homeassistant.components.sensor"),
        "homeassistant.components.binary_sensor": ModuleType(
            "homeassistant.components.binary_sensor"
        ),
        "homeassistant.helpers": ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.entity": ModuleType("homeassistant.helpers.entity"),
    }
    modules["homeassistant.components.sensor"].SensorEntity = _Entity
    modules["homeassistant.components.sensor"].SensorDeviceClass = Enum("SensorDeviceClass", "ENUM")
    modules["homeassistant.components.binary_sensor"].BinarySensorEntity = _Entity
    modules["homeassistant.components.binary_sensor"].BinarySensorDeviceClass = Enum(
        "BinarySensorDeviceClass", "OCCUPANCY"
    )
    modules["homeassistant.helpers.entity"].EntityCategory = Enum("EntityCategory", "DIAGNOSTIC")
    modules["homeassistant.helpers"].area_registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            async_get_area=lambda area_id: (
                SimpleNamespace(name="Kitchen") if area_id == "kitchen" else None
            )
        )
    )
    modules["homeassistant.helpers"].entity_registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(async_get=lambda _id: None)
    )
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    for name in ("custom_components.heima.sensor", "custom_components.heima.binary_sensor"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    sensor = importlib.import_module("custom_components.heima.sensor")
    binary_sensor = importlib.import_module("custom_components.heima.binary_sensor")
    yield sensor, binary_sensor
    for name in ("custom_components.heima.sensor", "custom_components.heima.binary_sensor"):
        sys.modules.pop(name, None)


def _automation_feed():
    definition = ReactionEntityDefinition(
        "lab_entry_on", "routine.actuation_bundle", "lab_room", None, "Lab Room"
    )
    return SimpleNamespace(
        states={definition.unique_id: "trial"},
        translated_name=lambda _definition, **_kwargs: "Lab Room routine",
    ), definition


def _occupancy_feed():
    definition = OccupancyEntityDefinition(
        "heima_v3_occupancy_room_lab_room", object(), "lab_room", None, "Lab Room"
    )
    return SimpleNamespace(facts={}), definition


def test_automation_name_reads_live_area_name(platforms):
    sensor, _binary_sensor = platforms
    definition = ReactionEntityDefinition(
        "kitchen_entry_on", "routine.actuation_bundle", "kitchen_room", "kitchen", None
    )
    feed = SimpleNamespace(
        states={},
        translated_name=lambda _definition, **kwargs: f"{kwargs['subject_name']} routine",
    )
    hass = SimpleNamespace(config=SimpleNamespace(language="en"))

    entity = sensor.HeimaAutomationEntity(hass, feed, definition)

    assert entity._attr_translation_placeholders["reaction_name"] == "Kitchen routine"


def test_occupancy_name_reads_live_area_name(platforms):
    _sensor, binary_sensor = platforms
    definition = OccupancyEntityDefinition(
        "heima_v3_occupancy_room_kitchen_room", object(), "kitchen_room", "kitchen", None
    )
    hass = SimpleNamespace(config=SimpleNamespace(language="en"))

    entity = binary_sensor.HeimaOccupancyEntity(hass, SimpleNamespace(facts={}), definition)

    assert entity._attr_translation_placeholders["room_name"] == "Kitchen"


@pytest.mark.parametrize("kind", ["automation", "occupancy"])
def test_registry_disabled_entity_never_writes_state(platforms, kind):
    sensor, binary_sensor = platforms
    hass = SimpleNamespace(config=SimpleNamespace(language="en"))
    if kind == "automation":
        feed, definition = _automation_feed()
        entity = sensor.HeimaAutomationEntity(hass, feed, definition)
        refresh = entity.refresh_state
    else:
        feed, definition = _occupancy_feed()
        entity = binary_sensor.HeimaOccupancyEntity(hass, feed, definition)
        refresh = entity.refresh_fact
    entity.entity_id = "sensor.disabled" if kind == "automation" else "binary_sensor.disabled"
    entity.add_to_platform_abort()
    refresh()
    entity.update_definition(definition)
    assert getattr(entity, "written", 0) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["automation", "occupancy"])
async def test_added_entity_writes_and_stops_after_removal(platforms, kind):
    sensor, binary_sensor = platforms
    hass = SimpleNamespace(config=SimpleNamespace(language="en"))
    if kind == "automation":
        feed, definition = _automation_feed()
        entity = sensor.HeimaAutomationEntity(hass, feed, definition)
        refresh = entity.refresh_state
    else:
        feed, definition = _occupancy_feed()
        entity = binary_sensor.HeimaOccupancyEntity(hass, feed, definition)
        refresh = entity.refresh_fact
    entity.entity_id = "sensor.added"
    await entity.async_added_to_hass()
    refresh()
    assert entity.written == 1
    await entity.async_will_remove_from_hass()
    refresh()
    assert entity.written == 1


def test_name_translations_use_ha_format_placeholders():
    translations = Path(__file__).resolve().parents[4] / "custom_components/heima/translations"
    for path in translations.glob("*.json"):
        text = path.read_text()
        assert "{{" not in text, path.name
        entities = json.loads(text)["entity"]
        assert "{room_name}" in entities["binary_sensor"]["room_occupancy"]["name"]
        assert entities["sensor"]["automation_state"]["name"] == "{reaction_name}"
