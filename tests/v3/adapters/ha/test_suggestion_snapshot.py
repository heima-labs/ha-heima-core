"""HA suggestion inputs are captured once and detached."""

from types import SimpleNamespace

from custom_components.heima.v3.adapters.ha import suggestion_snapshot


def test_snapshot_captures_registries_states_and_person_link(monkeypatch):
    area = SimpleNamespace(id="a", name="Living", floor_id="f", labels={"l"})
    floor = SimpleNamespace(floor_id="f", name="Ground", level=0)
    label = SimpleNamespace(label_id="l", name="Common")
    device = SimpleNamespace(id="d", area_id="a", labels={"l"})
    entity = SimpleNamespace(entity_id="sensor.temp", domain="sensor", device_id="d", area_id=None)
    registries = {
        "area_registry": SimpleNamespace(areas={"a": area}),
        "floor_registry": SimpleNamespace(floors={"f": floor}),
        "label_registry": SimpleNamespace(labels={"l": label}),
        "device_registry": SimpleNamespace(devices={"d": device}),
        "entity_registry": SimpleNamespace(entities={"sensor.temp": entity}),
    }
    monkeypatch.setattr(
        suggestion_snapshot,
        "import_module",
        lambda name: SimpleNamespace(async_get=lambda _hass: registries[name.rsplit(".", 1)[-1]]),
    )

    class Collection:
        def async_items(self):
            return [{"id": "p1", "user_id": "u1"}]

    attributes = {"device_class": "temperature", "unit_of_measurement": "°C", "nested": [1, 2]}
    state = SimpleNamespace(entity_id="sensor.temp", state="21.5", attributes=attributes)
    hass = SimpleNamespace(
        states=SimpleNamespace(async_all=lambda: [state]),
        data={"person": (Collection(), Collection(), object())},
    )

    snapshot = suggestion_snapshot.snapshot_suggestion_ha(hass)

    assert snapshot.areas[0].labels == frozenset({"l"})
    assert snapshot.floors[0].level == 0
    assert snapshot.labels[0].name == "Common"
    assert snapshot.devices[0].device_id == "d"
    assert snapshot.entities[0].device_class == "temperature"
    assert snapshot.entities[0].unit == "°C"
    assert snapshot.states[0].state == "21.5"
    assert snapshot.persons[0].linked_user_id == "u1"
    attributes["nested"].append(3)
    assert snapshot.states[0].attributes["nested"] == (1, 2)
