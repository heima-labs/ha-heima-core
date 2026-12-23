"""Effective Room names for HA presentation at read or delivery time."""

from collections.abc import Mapping
from importlib import import_module

from ...runtime.room_staging import Room


def room_effective_names(hass: object, rooms: Mapping[str, Room]) -> dict[str, str]:
    areas = import_module("homeassistant.helpers.area_registry").async_get(hass)
    return {
        room_id: room.display_name
        or getattr(areas.async_get_area(room.ha_area_id), "name", None)
        or room_id
        for room_id, room in rooms.items()
    }
