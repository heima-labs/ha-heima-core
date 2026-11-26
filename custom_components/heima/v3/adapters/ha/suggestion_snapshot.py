"""Capture HA inputs once for on-demand configuration suggestions."""

from collections.abc import Mapping
from importlib import import_module
from typing import Protocol, cast

from ...runtime.suggestion_snapshot import (
    AreaSnapshot,
    DeviceSnapshot,
    EntitySnapshot,
    FloorSnapshot,
    LabelSnapshot,
    PersonSnapshot,
    StateSnapshot,
    SuggestionHASnapshot,
)
from .change_set_snapshot import _person_collections


class _State(Protocol):
    entity_id: str
    state: str
    attributes: Mapping[str, object]


class _States(Protocol):
    def async_all(self) -> list[_State]: ...


class _Hass(Protocol):
    states: _States
    data: dict[str, object]


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _metadata(entry: object, state: StateSnapshot | None, name: str) -> str | None:
    direct = _text(getattr(entry, name, None))
    return direct if direct is not None or state is None else _text(state.attributes.get(name))


def snapshot_suggestion_ha(hass: object) -> SuggestionHASnapshot:
    """Detach registry rows and current states from Home Assistant objects."""
    ha = cast(_Hass, hass)
    area_registry = import_module("homeassistant.helpers.area_registry").async_get(hass)
    floor_registry = import_module("homeassistant.helpers.floor_registry").async_get(hass)
    label_registry = import_module("homeassistant.helpers.label_registry").async_get(hass)
    device_registry = import_module("homeassistant.helpers.device_registry").async_get(hass)
    entity_registry = import_module("homeassistant.helpers.entity_registry").async_get(hass)

    states = tuple(
        StateSnapshot(state.entity_id, state.state, state.attributes)
        for state in ha.states.async_all()
    )
    states_by_id = {state.entity_id: state for state in states}
    persons: dict[str, PersonSnapshot] = {}
    person_data = ha.data.get("person")
    if person_data is not None:
        for collection in _person_collections(person_data):
            for item in collection.async_items():
                person_id = cast(str, item["id"])
                persons[person_id] = PersonSnapshot(person_id, _text(item.get("user_id")))

    return SuggestionHASnapshot(
        areas=tuple(
            AreaSnapshot(area.id, area.name, area.floor_id, frozenset(area.labels))
            for area in area_registry.areas.values()
        ),
        floors=tuple(
            FloorSnapshot(floor.floor_id, floor.name, floor.level)
            for floor in floor_registry.floors.values()
        ),
        labels=tuple(
            LabelSnapshot(label.label_id, label.name) for label in label_registry.labels.values()
        ),
        devices=tuple(
            DeviceSnapshot(device.id, device.area_id, frozenset(device.labels))
            for device in device_registry.devices.values()
        ),
        entities=tuple(
            EntitySnapshot(
                entity.entity_id,
                entity.domain,
                _metadata(entity, states_by_id.get(entity.entity_id), "device_class"),
                _metadata(entity, states_by_id.get(entity.entity_id), "state_class"),
                _metadata(entity, states_by_id.get(entity.entity_id), "unit_of_measurement"),
                entity.device_id,
                entity.area_id,
                getattr(entity, "disabled_by", None) is None
                and getattr(entity, "hidden_by", None) is None
                and getattr(entity, "entity_category", None) is None,
            )
            for entity in entity_registry.entities.values()
        ),
        states=states,
        persons=tuple(persons.values()),
    )
