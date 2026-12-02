"""Freeze the HA inputs needed by Layer-2 change-set staging."""

from importlib import import_module
from typing import Protocol, cast

from ...runtime.actuator_staging import ActuatorDefinition
from ...runtime.person_producers import HAPersonSource
from ...runtime.person_staging import Person
from ...runtime.registry_candidate import RegistryHASnapshot
from ...runtime.sensor_staging import SensorDefinition
from ...runtime.staging_error import StagingFailure
from .binding_reader import HAStateRegistry
from .sensor_unit_snapshot import snapshot_quantitative_state_units


class _Hass(Protocol):
    states: HAStateRegistry


class _HAServices(Protocol):
    def async_services_for_domain(self, domain: str) -> dict[str, object]: ...


class _HassWithServices(Protocol):
    services: _HAServices


def snapshot_notify_services(hass: _HassWithServices) -> frozenset[str]:
    """Freeze current notify service names once for one staging pass."""
    return frozenset(hass.services.async_services_for_domain("notify"))


class _HAUser(Protocol):
    id: str


class _HAAuth(Protocol):
    async def async_get_users(self) -> list[_HAUser]: ...


class _PersonCollection(Protocol):
    def async_items(self) -> list[dict[str, object]]: ...


class _PersonData(Protocol):
    """HA `PersonData` (newer HA); older HA stores `(yaml, storage, component)`."""

    yaml_collection: _PersonCollection
    storage_collection: _PersonCollection


class _HassWithPersons(_Hass, Protocol):
    auth: _HAAuth
    data: dict[str, _PersonData | tuple[_PersonCollection, _PersonCollection, object]]


def _person_collections(data: object) -> tuple[_PersonCollection, ...]:
    """Read HA's YAML and storage person collections across both HA data layouts."""
    if hasattr(data, "storage_collection"):
        person_data = cast(_PersonData, data)
        return (person_data.yaml_collection, person_data.storage_collection)
    return cast(tuple[_PersonCollection, ...], data)[:2]


def snapshot_registry_ha(
    hass: _Hass,
    *,
    sensors: tuple[SensorDefinition, ...],
    actuators: tuple[ActuatorDefinition, ...],
) -> RegistryHASnapshot:
    """Read HA area names and referenced entity metadata once per staging pass."""
    area_registry = import_module("homeassistant.helpers.area_registry")
    areas = area_registry.async_get(hass).areas
    entity_names: dict[str, str] = {}
    for actuator in actuators:
        state = hass.states.get(actuator.entity_id)
        if state is None:
            continue
        name = state.attributes.get("friendly_name")
        entity_names[actuator.entity_id] = name if type(name) is str else actuator.entity_id
    return RegistryHASnapshot(
        {area_id: area.name for area_id, area in areas.items()},
        (),
        frozenset(),
        frozenset(),
        entity_names,
        snapshot_quantitative_state_units(hass.states, sensors),
    )


async def snapshot_registry_ha_with_persons(
    hass: _Hass,
    *,
    sensors: tuple[SensorDefinition, ...],
    actuators: tuple[ActuatorDefinition, ...],
    persons: tuple[Person, ...],
    allow_missing: bool = False,
) -> RegistryHASnapshot:
    """Read HA's Person/entity registries and authenticated user ids once."""
    base = snapshot_registry_ha(hass, sensors=sensors, actuators=actuators)
    if not persons:
        return base
    person_hass = cast(_HassWithPersons, hass)
    collections = person_hass.data.get("person")
    if collections is None and not allow_missing:
        raise StagingFailure("unknown_reference", None, "HA Person registry is unavailable").bind(
            "layer2", "person", persons[0].ha_person_id
        )
    items = {
        cast(str, item["id"]): item
        for collection in (_person_collections(collections) if collections is not None else ())
        for item in collection.async_items()
    }
    entity_registry = import_module("homeassistant.helpers.entity_registry")
    registered = entity_registry.async_get(person_hass).entities.values()
    entities = {
        entry.unique_id: entry.entity_id
        for entry in registered
        if entry.domain == "person" and entry.platform == "person"
    }
    for person in persons:
        if not allow_missing and (
            person.ha_person_id not in items or person.ha_person_id not in entities
        ):
            raise StagingFailure(
                "unknown_reference",
                "/ha_person_id",
                "Classified Person is absent from HA Person/entity registry",
            ).bind("layer2", "person", person.ha_person_id)
    sources = tuple(
        HAPersonSource(
            person.ha_person_id,
            entities[person.ha_person_id],
            len(cast(list[str], items[person.ha_person_id]["device_trackers"])),
        )
        for person in persons
        if person.ha_person_id in items and person.ha_person_id in entities
    )
    users = await person_hass.auth.async_get_users()
    return RegistryHASnapshot(
        base.area_names,
        sources,
        frozenset(user.id for user in users),
        base.calendar_ids,
        base.actuator_entity_names,
        base.sensor_state_units,
        base.solar_observer_location_fingerprint,
        {
            person.ha_person_id: cast(str | None, items[person.ha_person_id].get("user_id"))
            for person in persons
            if person.ha_person_id in items
        },
    )
