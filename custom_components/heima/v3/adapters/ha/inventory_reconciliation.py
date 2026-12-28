"""HA inventory capture and serialized system reconciliation outside engine cycles."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from hashlib import sha256
from importlib import import_module
from typing import Literal, Protocol, cast

from ...contracts.canonical_json import canonical_json_bytes
from ...runtime.configuration_suggestions import is_group_entity
from ...runtime.ha_inventory_snapshot import HaEntityRecord, HaInventorySnapshot
from ...runtime.health_projection import HealthProjection
from ...runtime.layer2_definition_json import encode_layer2_input
from ...runtime.layer2_record import layer2_input, read_layer2_record
from ...runtime.persistence_health import DurableWriteOutcome
from ...runtime.staging_error import StagingFailure, StaleChangeSetBase
from ...runtime.startup_runtime import SystemCompositionWriteFailure
from ...storage.read_composed_generation import StoredLayerDefinition
from .binding_reader import HAStateRegistry, HAStateView
from .change_set_snapshot import _person_collections, snapshot_registry_ha_with_persons
from .startup import HAStartupRuntime

_LOGGER = logging.getLogger(__name__)


class _Event(Protocol):
    data: Mapping[str, object]


class _ObservedPersonCollection(Protocol):
    def async_add_change_set_listener(
        self, callback: Callable[[object], Awaitable[None]]
    ) -> Callable[[], None]: ...


class _Bus(Protocol):
    def async_listen_once(self, event_type: str, callback: object) -> object: ...

    def async_listen(
        self, event_type: str, callback: Callable[[object], Awaitable[None]]
    ) -> Callable[[], None]: ...


class _Hass(Protocol):
    states: HAStateRegistry
    bus: _Bus
    data: dict[str, object]


def _text(value: object) -> str | None:
    return str(value) if isinstance(value, str) else None


def _metadata(
    state: HAStateView | None, previous: HaEntityRecord | None
) -> tuple[str | None, str | None, str | None, bool | None]:
    if state is None or state.state in ("unavailable", "unknown"):
        return (
            (None, None, None, None)
            if previous is None
            else (
                previous.device_class,
                previous.state_class,
                previous.unit_of_measurement,
                previous.is_group,
            )
        )
    attributes = state.attributes
    return (
        _text(attributes.get("device_class")),
        _text(attributes.get("state_class")),
        _text(attributes.get("unit_of_measurement")),
        is_group_entity(attributes),
    )


def snapshot_inventory(hass: _Hass, previous: HaInventorySnapshot) -> HaInventorySnapshot:
    """Capture stable registry identity and retain valid state metadata across restarts."""
    area = import_module("homeassistant.helpers.area_registry").async_get(hass)
    floor = import_module("homeassistant.helpers.floor_registry").async_get(hass)
    device = import_module("homeassistant.helpers.device_registry").async_get(hass)
    entity = import_module("homeassistant.helpers.entity_registry").async_get(hass)
    prior = {item.entity_id: item for item in previous.entities}
    persons: dict[str, str | None] = {}
    person_data = hass.data.get("person")
    if person_data is not None:
        for collection in _person_collections(person_data):
            for item in collection.async_items():
                person_id = item.get("id")
                if isinstance(person_id, str):
                    persons[person_id] = _text(item.get("user_id"))
    entities = []
    for row in entity.entities.values():
        state = hass.states.get(row.entity_id)
        device_class, state_class, unit, group = _metadata(state, prior.get(row.entity_id))
        category = _text(row.entity_category)
        entities.append(
            HaEntityRecord(
                row.entity_id,
                row.device_id,
                row.area_id,
                row.domain,
                row.disabled_by is not None,
                row.hidden_by is not None,
                cast(Literal["config", "diagnostic"], category)
                if category in ("config", "diagnostic")
                else None,
                device_class,
                state_class,
                unit,
                group,
            )
        )
    return HaInventorySnapshot(
        areas=tuple(sorted((row.id, row.floor_id) for row in area.areas.values())),
        floors=tuple(sorted((row.floor_id, row.level) for row in floor.floors.values())),
        devices=tuple(sorted((row.id, row.area_id) for row in device.devices.values())),
        entities=tuple(sorted(entities, key=lambda row: row.entity_id)),
        persons=tuple(sorted(persons.items())),
    )


def reconciliation_operation_id(base: str | None, snapshot: HaInventorySnapshot) -> str:
    """D-RC2-2: equal base and input retry the same durable command."""
    return sha256(
        canonical_json_bytes(
            {
                "base_composed_generation_id": base,
                "snapshot": encode_layer2_input("inventory_snapshot", snapshot),
            }
        )
    ).hexdigest()


class HAInventoryReconciler:
    """Own one live snapshot, one reconciliation task and changed-work signal."""

    def __init__(self, hass: _Hass, runtime: HAStartupRuntime, health: HealthProjection) -> None:
        self._hass = hass
        self._runtime = runtime
        self._health = health
        self.snapshot: HaInventorySnapshot | None = None
        self._entity_index: dict[str, HaEntityRecord] = {}
        self._task: asyncio.Task[None] | None = None
        self._changed = False
        self._pending_write = False
        self._closed = False
        self._unsubscribers: list[Callable[[], None]] = []

    def start(self) -> None:
        """Called only after HA started and the stored composition was restaged."""
        if self._closed or self.snapshot is not None:
            return
        active = self._runtime.active_composition
        if self._runtime.stored_composition is not None and active is None:
            return
        stored = (
            HaInventorySnapshot()
            if active is None
            else cast(
                HaInventorySnapshot,
                layer2_input(
                    read_layer2_record(cast(StoredLayerDefinition, active.records[0])),
                    "inventory_snapshot",
                ),
            )
        )
        self.snapshot = snapshot_inventory(self._hass, stored)
        self._entity_index = {row.entity_id: row for row in self.snapshot.entities}
        for module_name, event_name in (
            ("area_registry", "EVENT_AREA_REGISTRY_UPDATED"),
            ("floor_registry", "EVENT_FLOOR_REGISTRY_UPDATED"),
            ("device_registry", "EVENT_DEVICE_REGISTRY_UPDATED"),
            ("entity_registry", "EVENT_ENTITY_REGISTRY_UPDATED"),
        ):
            module = import_module("homeassistant.helpers." + module_name)
            self._unsubscribers.append(
                self._hass.bus.async_listen(getattr(module, event_name), self._on_registry_event)
            )
        const = import_module("homeassistant.const")
        self._unsubscribers.append(
            self._hass.bus.async_listen(const.EVENT_STATE_CHANGED, self._on_state_event)
        )
        person_data = self._hass.data.get("person")
        if person_data is not None:
            for collection in _person_collections(person_data):
                self._unsubscribers.append(
                    cast(_ObservedPersonCollection, collection).async_add_change_set_listener(
                        self._on_person_change
                    )
                )
        self._unsubscribers.append(self._runtime.writer_host.listen_outcome(self._write_outcome))
        self._changed = True
        self._wake()

    async def _on_registry_event(self, event: object) -> None:
        self._registry_changed(event)

    async def _on_state_event(self, event: object) -> None:
        self._state_changed(event)

    async def _on_person_change(self, changes: object) -> None:
        self._registry_changed(changes)

    def _registry_changed(self, _event: object) -> None:
        current = self.snapshot
        if current is None or self._closed:
            return
        updated = snapshot_inventory(self._hass, current)
        if updated != current:
            self.snapshot = updated
            self._entity_index = {row.entity_id: row for row in updated.entities}
            self._changed = True
            self._wake()

    def _state_changed(self, event: object) -> None:
        current = self.snapshot
        if current is None or self._closed:
            return
        entity_id = cast(_Event, event).data.get("entity_id")
        prior = self._entity_index.get(entity_id) if isinstance(entity_id, str) else None
        if prior is None:
            return
        state = self._hass.states.get(prior.entity_id)
        values = _metadata(state, prior)
        if values == (
            prior.device_class,
            prior.state_class,
            prior.unit_of_measurement,
            prior.is_group,
        ):
            return
        updated = replace(
            prior,
            device_class=values[0],
            state_class=values[1],
            unit_of_measurement=values[2],
            is_group=values[3],
        )
        self.snapshot = replace(
            current,
            entities=tuple(
                updated if row.entity_id == entity_id else row for row in current.entities
            ),
        )
        self._entity_index[prior.entity_id] = updated
        self._changed = True
        self._wake()

    def _write_outcome(self, outcome: DurableWriteOutcome) -> None:
        if self._pending_write and outcome.outcome == "committed":
            self._changed = True
            self._wake()

    def _wake(self) -> None:
        if not self._closed and (self._task is None or self._task.done()):
            self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        while self._changed and not self._closed:
            self._changed = False
            inventory = self.snapshot
            if inventory is None:
                return
            active = self._runtime.active_composition
            base = None if active is None else active.producers.manifest.composed_generation_id
            stored = (
                HaInventorySnapshot()
                if active is None
                else cast(
                    HaInventorySnapshot,
                    layer2_input(
                        read_layer2_record(cast(StoredLayerDefinition, active.records[0])),
                        "inventory_snapshot",
                    ),
                )
            )
            if inventory == stored:
                self._resolve_pending()
                continue
            try:
                ha = await snapshot_registry_ha_with_persons(
                    self._hass,
                    sensors=() if active is None else active.registry.sensors.sensors,
                    actuators=() if active is None else active.registry.actuators.actuators,
                    persons=() if active is None else active.registry.persons.persons,
                )
                await self._runtime.commit_system_reconciliation(
                    inventory,
                    ha,
                    base_composed_generation_id=base,
                    operation_id=reconciliation_operation_id(base, inventory),
                )
            except StaleChangeSetBase:
                self._changed = True
                continue
            except StagingFailure:
                _LOGGER.exception("Heima V3 inventory reconciliation staging failed")
                self._resolve_pending()
            except SystemCompositionWriteFailure:
                self._pending_write = True
                _LOGGER.exception("Heima V3 inventory reconciliation write failed")
                continue
            except ValueError:
                if self._runtime.restage_mismatch:
                    _LOGGER.error(
                        "Heima V3 stored_composition_restage_mismatch blocks reconciliation"
                    )
                else:
                    _LOGGER.exception("Heima V3 inventory reconciliation failed")
                self._resolve_pending()
            except Exception:
                _LOGGER.exception("Heima V3 inventory reconciliation failed unexpectedly")
            else:
                self._resolve_pending()
        self._task = None

    def _resolve_pending(self) -> None:
        if self._pending_write:
            self._pending_write = False
            self._health.release_failed_composition()

    async def aclose(self) -> None:
        self._closed = True
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
