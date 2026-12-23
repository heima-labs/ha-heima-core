"""One HA presentation rule for active and removed Rooms."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import room_effective_names as subject
from custom_components.heima.v3.runtime.room_staging import Room


@pytest.mark.parametrize(
    ("display_name", "area_name", "room_id", "expected"),
    [
        ("Preferred", "Area", "living", "Preferred"),
        (None, "Area", "living", "Area"),
        (None, None, "living", "living"),
        (None, None, "removed", "removed"),
    ],
)
def test_room_effective_name(monkeypatch, display_name, area_name, room_id, expected):
    areas = SimpleNamespace(
        async_get_area=lambda _id: SimpleNamespace(name=area_name) if area_name else None
    )
    monkeypatch.setattr(
        subject, "import_module", lambda _name: SimpleNamespace(async_get=lambda _hass: areas)
    )
    room = Room(room_id, "area", display_name, None)
    assert subject.room_effective_names(object(), {room_id: room}) == {room_id: expected}
