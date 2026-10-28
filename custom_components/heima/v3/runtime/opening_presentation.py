"""Shared en/it Opening labels for stable staging and effective-name rendering."""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal

from .room_staging import StagedRoomInventory, presentation_name_key, render_effective_name

if TYPE_CHECKING:
    from .topology_staging import Opening

type OpeningLocale = Literal["en", "it"]
SHIPPED_OPENING_LOCALES: tuple[OpeningLocale, ...] = ("en", "it")

_EN_TYPE = {
    "door": "door",
    "window": "window",
    "door_window": "door window",
    "passage": "passage",
}
_IT_TYPE = {
    "door": "porta",
    "window": "finestra",
    "door_window": "portafinestra",
    "passage": "passaggio",
}
_EN_ORIENTATION = {
    "north": "North",
    "northeast": "Northeast",
    "east": "East",
    "southeast": "Southeast",
    "south": "South",
    "southwest": "Southwest",
    "west": "West",
    "northwest": "Northwest",
}
_IT_ORIENTATION = {
    "north": "nord",
    "northeast": "nord-est",
    "east": "est",
    "southeast": "sud-est",
    "south": "sud",
    "southwest": "sud-ovest",
    "west": "ovest",
    "northwest": "nord-ovest",
}


def opening_translated_prefix(opening: "Opening", locale: OpeningLocale) -> str:
    """Render only closed opening fields; the Room name is resolved separately."""
    if locale == "en":
        noun = _EN_TYPE[opening.type]
        direction = (
            _EN_ORIENTATION[opening.orientation] if opening.orientation is not None else None
        )
        return f"{direction} {noun}" if direction is not None else noun.capitalize()
    if locale == "it":
        noun = _IT_TYPE[opening.type]
        direction = (
            _IT_ORIENTATION[opening.orientation] if opening.orientation is not None else None
        )
        return f"{noun.capitalize()} {direction}" if direction is not None else noun.capitalize()
    raise ValueError("Opening locale is not shipped")


def opening_composed_collision_key(opening: "Opening", locale: OpeningLocale) -> tuple[str, str]:
    return presentation_name_key(
        opening_translated_prefix(opening, locale), explicit=False
    ), opening.room_id


def render_opening_name(
    opening: "Opening",
    rooms: StagedRoomInventory,
    *,
    locale: OpeningLocale,
    live_area_names: Mapping[str, str],
) -> str:
    """Read effective Room presentation at render time, without a semantic fingerprint."""
    if locale not in SHIPPED_OPENING_LOCALES:
        raise ValueError("Opening locale is not shipped")
    if opening.display_name is not None:
        return opening.display_name.strip()
    room = rooms.by_id[opening.room_id]
    if room.display_name is not None:
        room_name = render_effective_name(room.display_name)
    else:
        assert room.ha_area_id is not None
        room_name = render_effective_name(live_area_names[room.ha_area_id])
    return f"{opening_translated_prefix(opening, locale)} · {room_name}"
