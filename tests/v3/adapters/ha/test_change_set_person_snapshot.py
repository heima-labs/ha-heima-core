"""Person staging takes HA storage identity, entity registry and user snapshot."""

from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.runtime.person_staging import Person


@pytest.mark.asyncio
@pytest.mark.parametrize("layout", ["tuple", "person_data"])
async def test_person_snapshot_resolves_stable_id_and_linked_user(monkeypatch, layout):
    area = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    entities = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            entities={
                "person.resident": SimpleNamespace(
                    domain="person",
                    platform="person",
                    unique_id="person-1",
                    entity_id="person.resident",
                )
            }
        )
    )
    monkeypatch.setattr(
        change_set_snapshot,
        "import_module",
        lambda name: entities if name.endswith("entity_registry") else area,
    )

    class Collection:
        def async_items(self):
            return [{"id": "person-1", "device_trackers": ["device_tracker.phone"]}]

    async def users():
        return [SimpleNamespace(id="resident-1")]

    hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda _entity_id: None),
        data={
            "person": (Collection(), Collection(), object())
            if layout == "tuple"
            # Newer HA: dataclass PersonData(entity_component, storage_collection, yaml_collection).
            else SimpleNamespace(
                entity_component=object(),
                storage_collection=Collection(),
                yaml_collection=Collection(),
            )
        },
        auth=SimpleNamespace(async_get_users=users),
    )
    snapshot = await change_set_snapshot.snapshot_registry_ha_with_persons(
        hass,
        sensors=(),
        actuators=(),
        persons=(Person("person-1", "resident", "resident-1"),),
    )
    assert snapshot.user_ids == frozenset({"resident-1"})
    assert snapshot.person_sources[0].ha_person_id == "person-1"
    assert snapshot.person_sources[0].entity_id == "person.resident"
    assert snapshot.person_sources[0].device_tracker_count == 1


@pytest.mark.asyncio
async def test_person_snapshot_rejects_missing_person_registry(monkeypatch):
    area = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _entity_id: None), data={})
    with pytest.raises(ValueError, match="Person registry"):
        await change_set_snapshot.snapshot_registry_ha_with_persons(
            hass,
            sensors=(),
            actuators=(),
            persons=(Person("person-1", "resident", None),),
        )
