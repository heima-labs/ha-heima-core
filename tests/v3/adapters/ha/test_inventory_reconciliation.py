"""Live HA inventory input and serialized reconciliation behavior."""

import asyncio
import inspect
import sys
import threading
from types import ModuleType, SimpleNamespace

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components import heima
from custom_components.heima.v3.adapters.ha import inventory_reconciliation as subject
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    HaEntityRecord,
    HaInventorySnapshot,
)
from custom_components.heima.v3.runtime.persistence_health import DurableWriteOutcome
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure, StaleChangeSetBase
from custom_components.heima.v3.runtime.startup_runtime import SystemCompositionWriteFailure
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    SystemComposedGenerationWrite,
)


class _Collection:
    def __init__(self):
        self.items = [{"id": "person-1", "user_id": "user-1"}]

    def async_items(self):
        return self.items


def _registries(monkeypatch, hass):
    modules = {
        "area_registry": SimpleNamespace(
            async_get=lambda _: hass.areas, EVENT_AREA_REGISTRY_UPDATED="area_changed"
        ),
        "floor_registry": SimpleNamespace(
            async_get=lambda _: hass.floors, EVENT_FLOOR_REGISTRY_UPDATED="floor_changed"
        ),
        "device_registry": SimpleNamespace(
            async_get=lambda _: hass.devices, EVENT_DEVICE_REGISTRY_UPDATED="device_changed"
        ),
        "entity_registry": SimpleNamespace(
            async_get=lambda _: hass.entities, EVENT_ENTITY_REGISTRY_UPDATED="entity_changed"
        ),
    }
    monkeypatch.setattr(subject, "import_module", lambda name: modules[name.rsplit(".", 1)[-1]])


@pytest.mark.spec("CA4-254/S1")
@pytest.mark.spec("CA4-254/S2")
def test_snapshot_ignores_names_and_retains_metadata_without_valid_state(monkeypatch):
    state = SimpleNamespace(
        state="on",
        attributes={
            "device_class": "motion",
            "state_class": "measurement",
            "unit_of_measurement": "%",
            "entity_id": ["light.kitchen"],
        },
    )
    states = {"sensor.kitchen": state}
    hass = SimpleNamespace(
        areas=SimpleNamespace(
            areas={"kitchen": SimpleNamespace(id="kitchen", name="Kitchen", floor_id=None)}
        ),
        floors=SimpleNamespace(floors={}),
        devices=SimpleNamespace(
            devices={"device-1": SimpleNamespace(id="device-1", area_id="kitchen")}
        ),
        entities=SimpleNamespace(
            entities={
                "sensor.kitchen": SimpleNamespace(
                    entity_id="sensor.kitchen",
                    device_id="device-1",
                    area_id=None,
                    domain="sensor",
                    disabled_by=None,
                    hidden_by=None,
                    entity_category=None,
                    name="Old name",
                )
            }
        ),
        data={"person": (_Collection(), _Collection(), object())},
        states=SimpleNamespace(get=lambda entity_id: states.get(entity_id)),
    )
    _registries(monkeypatch, hass)
    first = subject.snapshot_inventory(hass, HaInventorySnapshot())
    assert first.entities[0].is_group is True
    hass.areas.areas["kitchen"].name = "Renamed Kitchen"
    hass.entities.entities["sensor.kitchen"].name = "Renamed sensor"
    assert subject.snapshot_inventory(hass, first) == first
    for unavailable in ("unavailable", "unknown"):
        states["sensor.kitchen"] = SimpleNamespace(state=unavailable, attributes={})
        assert subject.snapshot_inventory(hass, first) == first
    states.clear()
    assert subject.snapshot_inventory(hass, first) == first
    assert subject.snapshot_inventory(hass, HaInventorySnapshot()).entities[0].device_class is None


@pytest.mark.spec("CA4-254/S4")
@pytest.mark.spec("CA4-254/S14")
@pytest.mark.asyncio
@pytest.mark.parametrize("stale", [False, True])
async def test_changes_during_commit_coalesce_and_stale_base_retries(monkeypatch, stale):
    calls = []
    entered = asyncio.Event()
    proceed = asyncio.Event()
    inventory = HaInventorySnapshot(areas=(("kitchen", None),))
    snapshots = [inventory]
    listeners = {}

    class Bus:
        def async_listen(self, name, listener):
            listeners[name] = listener
            return lambda: listeners.pop(name, None)

    class Writer:
        def listen_outcome(self, listener):
            listeners["outcome"] = listener
            return lambda: None

    class Runtime:
        active_composition = None
        stored_composition = None
        writer_host = Writer()

        async def commit_system_reconciliation(
            self, current, _ha, *, base_composed_generation_id, operation_id
        ):
            calls.append(current)
            if len(calls) == 1:
                entered.set()
                await proceed.wait()
                if stale:
                    raise StaleChangeSetBase()
            return None

    hass = SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace())

    def capture_snapshot(source, prior):
        assert source is hass
        assert isinstance(prior, HaInventorySnapshot)
        return snapshots[-1]

    monkeypatch.setattr(subject, "snapshot_inventory", capture_snapshot)
    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    monkeypatch.setattr(
        subject,
        "import_module",
        lambda name: SimpleNamespace(
            EVENT_AREA_REGISTRY_UPDATED="area_changed",
            EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
            EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
            EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
            EVENT_STATE_CHANGED="state_changed",
        ),
    )
    reconciler = subject.HAInventoryReconciler(hass, Runtime(), SimpleNamespace())
    reconciler.start()
    await entered.wait()
    for area in ("study", "bedroom", "bathroom"):
        snapshots.append(HaInventorySnapshot(areas=(("kitchen", None), (area, None))))
        await listeners["area_changed"](object())
    proceed.set()
    await reconciler._task
    assert calls == [inventory, snapshots[-1]]
    listeners["outcome"](DurableWriteOutcome("other", "committed", False))
    assert reconciler._task is None and calls == [inventory, snapshots[-1]]
    await reconciler.aclose()


async def async_snapshot(*_args, **_kwargs):
    return object()


@pytest.mark.spec("CA4-254/S14")
@pytest.mark.spec("CA4-254/S19")
@pytest.mark.asyncio
async def test_active_runtime_reconciles_from_stored_base(monkeypatch, tmp_path):
    runtime = await start_ha_runtime(tmp_path / "active-inventory.sqlite3")
    try:
        ha = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", None),)),
            ha,
            base_composed_generation_id=None,
            operation_id="initial",
        )
        assert first is not None
        current = HaInventorySnapshot(areas=(("kitchen", None), ("study", None)))
        monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _stored: current)
        monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
        monkeypatch.setattr(
            subject,
            "import_module",
            lambda name: SimpleNamespace(
                EVENT_AREA_REGISTRY_UPDATED="area_changed",
                EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
                EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
                EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
                EVENT_STATE_CHANGED="state_changed",
            ),
        )

        class Bus:
            def async_listen(self, _name, _callback):
                return lambda: None

        original_commit = runtime.commit_system_reconciliation

        async def checked_commit(
            snapshot, ha_snapshot, *, base_composed_generation_id, operation_id
        ):
            assert snapshot == current
            assert base_composed_generation_id == first.composed_generation_id
            assert operation_id == subject.reconciliation_operation_id(
                first.composed_generation_id, current
            )
            return await original_commit(
                snapshot,
                ha_snapshot,
                base_composed_generation_id=base_composed_generation_id,
                operation_id=operation_id,
            )

        monkeypatch.setattr(runtime, "commit_system_reconciliation", checked_commit)
        reconciler = subject.HAInventoryReconciler(
            SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace()),
            runtime,
            SimpleNamespace(release_failed_composition=lambda: None),
        )
        monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_ha_snapshot)
        reconciler.start()
        assert reconciler.snapshot == current
        await reconciler._task
        active = runtime.active_composition
        assert active is not None
        assert (
            active.producers.manifest.previous_composed_generation_id
            == first.composed_generation_id
        )
        assert set(active.registry.rooms.by_id) == {"kitchen", "study"}
        await reconciler.aclose()
    finally:
        await runtime.aclose()


async def async_ha_snapshot(*_args, **_kwargs):
    return RegistryHASnapshot({}, (), frozenset(), frozenset(), {})


@pytest.mark.spec("CA4-254/S15")
@pytest.mark.spec("CA4-254/S19")
@pytest.mark.asyncio
@pytest.mark.parametrize("fail_first", [False, True])
async def test_live_first_start_and_failed_system_write_retry(monkeypatch, tmp_path, fail_first):
    runtime = await start_ha_runtime(tmp_path / "live-first-inventory.sqlite3")
    try:
        callbacks = {}
        current = HaInventorySnapshot(areas=(("kitchen", None),))
        releases = []

        class Bus:
            def async_listen(self, name, callback):
                callbacks[name] = callback
                return lambda: callbacks.pop(name, None)

        monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _prior: current)
        monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_ha_snapshot)
        monkeypatch.setattr(
            subject,
            "import_module",
            lambda name: SimpleNamespace(
                EVENT_AREA_REGISTRY_UPDATED="area_changed",
                EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
                EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
                EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
                EVENT_STATE_CHANGED="state_changed",
            ),
        )
        if fail_first:
            original = SystemComposedGenerationWrite.__call__
            failed = False

            def fail_once(self, connection):
                nonlocal failed
                if not failed:
                    failed = True
                    raise RuntimeError("injected system write failure")
                return original(self, connection)

            monkeypatch.setattr(SystemComposedGenerationWrite, "__call__", fail_once)
        reconciler = subject.HAInventoryReconciler(
            SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace()),
            runtime,
            SimpleNamespace(release_failed_composition=lambda: releases.append(True)),
        )
        reconciler.start()
        await reconciler._task
        if fail_first:
            assert runtime.active_composition is None and reconciler._pending_write
            current = HaInventorySnapshot(areas=(("kitchen", None), ("study", None)))
            await callbacks["area_changed"](object())
            await reconciler._task
            assert releases == [True]
        active = runtime.active_composition
        assert active is not None
        assert active.producers.manifest.previous_composed_generation_id is None
        assert set(active.registry.rooms.by_id) == (
            {"kitchen", "study"} if fail_first else {"kitchen"}
        )
        await reconciler.aclose()
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S5")
@pytest.mark.asyncio
async def test_stored_snapshot_equal_to_live_skips_reconciliation(monkeypatch, tmp_path):
    runtime = await start_ha_runtime(tmp_path / "same-inventory.sqlite3")
    try:
        inventory = HaInventorySnapshot(areas=(("kitchen", None),))
        first = await runtime.commit_system_reconciliation(
            inventory,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
            base_composed_generation_id=None,
            operation_id="initial",
        )
        assert first is not None
        monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _stored: inventory)
        monkeypatch.setattr(
            subject,
            "import_module",
            lambda name: SimpleNamespace(
                EVENT_AREA_REGISTRY_UPDATED="area_changed",
                EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
                EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
                EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
                EVENT_STATE_CHANGED="state_changed",
            ),
        )

        async def unexpected_commit(*_args, **_kwargs):
            pytest.fail("Equal inventory must not reconcile")

        monkeypatch.setattr(runtime, "commit_system_reconciliation", unexpected_commit)

        class Bus:
            def async_listen(self, _name, _callback):
                return lambda: None

        reconciler = subject.HAInventoryReconciler(
            SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace()),
            runtime,
            SimpleNamespace(release_failed_composition=lambda: None),
        )
        reconciler.start()
        await reconciler._task
        await reconciler.aclose()
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S14")
@pytest.mark.asyncio
async def test_active_definitions_are_the_ha_commit_snapshot_inputs(monkeypatch, tmp_path):
    stored_runtime = await start_ha_runtime(tmp_path / "snapshot-inputs.sqlite3")
    try:
        first = await stored_runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", None),)),
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
            base_composed_generation_id=None,
            operation_id="initial",
        )
        assert first is not None
        preview = stored_runtime.active_composition
        assert preview is not None
        sensors, actuators, persons = ((object(),), (object(),), (object(),))
        active = SimpleNamespace(
            producers=preview.producers,
            records=preview.records,
            registry=SimpleNamespace(
                sensors=SimpleNamespace(sensors=sensors),
                actuators=SimpleNamespace(actuators=actuators),
                persons=SimpleNamespace(persons=persons),
            ),
        )
        current = HaInventorySnapshot(areas=(("kitchen", None), ("study", None)))
        calls = []
        hass = SimpleNamespace(data={}, states=SimpleNamespace())

        class Bus:
            def async_listen(self, _name, _callback):
                return lambda: None

        hass.bus = Bus()

        class Writer:
            def listen_outcome(self, _callback):
                return lambda: None

        class Runtime:
            active_composition = active
            stored_composition = None
            writer_host = Writer()

            async def commit_system_reconciliation(
                self, snapshot, ha, *, base_composed_generation_id, operation_id
            ):
                calls.append((snapshot, ha, base_composed_generation_id, operation_id))
                return None

        token = object()

        async def capture_ha(source, *, sensors, actuators, persons):
            assert source is hass
            assert sensors is active.registry.sensors.sensors
            assert actuators is active.registry.actuators.actuators
            assert persons is active.registry.persons.persons
            return token

        monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _prior: current)
        monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", capture_ha)
        monkeypatch.setattr(
            subject,
            "import_module",
            lambda name: SimpleNamespace(
                EVENT_AREA_REGISTRY_UPDATED="area_changed",
                EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
                EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
                EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
                EVENT_STATE_CHANGED="state_changed",
            ),
        )
        reconciler = subject.HAInventoryReconciler(
            hass, Runtime(), SimpleNamespace(release_failed_composition=lambda: None)
        )
        reconciler.start()
        await reconciler._task
        assert calls == [
            (
                current,
                token,
                first.composed_generation_id,
                subject.reconciliation_operation_id(first.composed_generation_id, current),
            )
        ]
        await reconciler.aclose()
    finally:
        await stored_runtime.aclose()


@pytest.mark.spec("CA4-254/S15")
def test_operation_id_depends_only_on_base_and_projected_snapshot():
    first = HaInventorySnapshot(areas=(("kitchen", None),))
    second = HaInventorySnapshot(areas=(("study", None),))
    assert subject.reconciliation_operation_id(None, first) == subject.reconciliation_operation_id(
        None, first
    )
    assert subject.reconciliation_operation_id(None, first) != subject.reconciliation_operation_id(
        None, second
    )
    assert subject.reconciliation_operation_id(None, first) != subject.reconciliation_operation_id(
        "base", first
    )


@pytest.mark.spec("CA4-254/S14")
@seed(3145)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789", min_size=1, max_size=12))
@settings(max_examples=30)
def test_property_operation_id_is_stable_and_changes_with_inventory(area_id):
    snapshot = HaInventorySnapshot(areas=((area_id, None),))
    identity = subject.reconciliation_operation_id("base", snapshot)
    assert identity == subject.reconciliation_operation_id("base", snapshot)
    assert identity != subject.reconciliation_operation_id(
        "base", HaInventorySnapshot(areas=((area_id + "_new", None),))
    )


@pytest.mark.spec("CA4-254/S15")
@pytest.mark.spec("CA4-254/S19")
@pytest.mark.asyncio
@pytest.mark.parametrize("trigger", ["snapshot", "committed_write"])
async def test_failed_write_waits_for_trigger_then_releases_health(monkeypatch, trigger):
    inventory = HaInventorySnapshot(areas=(("kitchen", None),))
    callbacks = {}
    attempts = []
    releases = []

    class Bus:
        def async_listen(self, name, callback):
            callbacks[name] = callback
            return lambda: callbacks.pop(name, None)

    class Writer:
        def listen_outcome(self, callback):
            callbacks["outcome"] = callback
            return lambda: callbacks.pop("outcome", None)

    class Runtime:
        active_composition = None
        stored_composition = None
        writer_host = Writer()

        async def commit_system_reconciliation(self, current, _ha, **_kwargs):
            attempts.append(current)
            if len(attempts) == 1:
                raise SystemCompositionWriteFailure("write failed")
            return None

    monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _prior: inventory)
    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    monkeypatch.setattr(
        subject,
        "import_module",
        lambda name: SimpleNamespace(
            EVENT_AREA_REGISTRY_UPDATED="area_changed",
            EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
            EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
            EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
            EVENT_STATE_CHANGED="state_changed",
        ),
    )
    reconciler = subject.HAInventoryReconciler(
        SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace()),
        Runtime(),
        SimpleNamespace(release_failed_composition=lambda: releases.append(True)),
    )
    reconciler._registry_changed(object())
    assert reconciler.snapshot is None and attempts == []
    reconciler.start()
    await reconciler._task
    assert len(attempts) == 1 and reconciler._pending_write and not releases
    if trigger == "snapshot":
        inventory = HaInventorySnapshot(areas=(("kitchen", None), ("study", None)))
        await callbacks["area_changed"](object())
    else:
        callbacks["outcome"](DurableWriteOutcome("other", "committed", False))
    await reconciler._task
    assert len(attempts) == 2 and releases == [True]
    await reconciler.aclose()


@pytest.mark.spec("CA4-254/S15")
@pytest.mark.asyncio
async def test_staging_failure_after_failed_write_releases_pending_work(monkeypatch):
    inventory = HaInventorySnapshot(areas=(("kitchen", None),))
    releases = []

    class Runtime:
        active_composition = None
        stored_composition = None

        async def commit_system_reconciliation(self, *_args, **_kwargs):
            raise StagingFailure("unknown_reference", "/ha_area_id", "missing area")

    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    reconciler = subject.HAInventoryReconciler(
        SimpleNamespace(data={}, states=SimpleNamespace(), bus=SimpleNamespace()),
        Runtime(),
        SimpleNamespace(release_failed_composition=lambda: releases.append(True)),
    )
    reconciler.snapshot = inventory
    reconciler._pending_write = True
    reconciler._changed = True
    await reconciler._run()
    assert not reconciler._pending_write and releases == [True]


@pytest.mark.spec("CA4-254/S4")
@pytest.mark.spec("CA4-254/S15")
@pytest.mark.asyncio
async def test_change_during_failed_write_retries_with_latest_snapshot(monkeypatch):
    current = HaInventorySnapshot(areas=(("kitchen", None),))
    entered = asyncio.Event()
    proceed = asyncio.Event()
    calls = []
    releases = []
    callbacks = {}

    class Bus:
        def async_listen(self, name, callback):
            callbacks[name] = callback
            return lambda: callbacks.pop(name, None)

    class Writer:
        def listen_outcome(self, _callback):
            return lambda: None

    class Runtime:
        active_composition = None
        stored_composition = None
        writer_host = Writer()

        async def commit_system_reconciliation(self, snapshot, _ha, **_kwargs):
            calls.append(snapshot)
            if len(calls) == 1:
                entered.set()
                await proceed.wait()
                raise SystemCompositionWriteFailure("write failed")
            return None

    monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _prior: current)
    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    monkeypatch.setattr(
        subject,
        "import_module",
        lambda name: SimpleNamespace(
            EVENT_AREA_REGISTRY_UPDATED="area_changed",
            EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
            EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
            EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
            EVENT_STATE_CHANGED="state_changed",
        ),
    )
    reconciler = subject.HAInventoryReconciler(
        SimpleNamespace(bus=Bus(), data={}, states=SimpleNamespace()),
        Runtime(),
        SimpleNamespace(release_failed_composition=lambda: releases.append(True)),
    )
    reconciler.start()
    await entered.wait()
    current = HaInventorySnapshot(areas=(("kitchen", None), ("study", None)))
    await callbacks["area_changed"](object())
    proceed.set()
    await reconciler._task
    assert calls == [HaInventorySnapshot(areas=(("kitchen", None),)), current]
    assert releases == [True]
    await reconciler.aclose()


@pytest.mark.spec("CA4-254/S4")
@pytest.mark.asyncio
async def test_bus_and_person_notifications_run_on_loop(monkeypatch):
    loop = asyncio.get_running_loop()
    callbacks = {}
    errors = []
    row = HaEntityRecord(
        "sensor.kitchen", None, None, "sensor", False, False, None, None, None, None, None
    )
    snapshots = [HaInventorySnapshot(areas=(("kitchen", None),), entities=(row,))]
    calls = []
    states = {}

    class Bus:
        def async_listen(self, name, listener):
            callbacks[name] = listener
            return lambda: None

        async def fire(self, name, event):
            listener = callbacks[name]
            if inspect.iscoroutinefunction(listener):
                await listener(event)
            else:

                def invoke():
                    try:
                        listener(event)
                    except Exception as exc:
                        errors.append(exc)

                thread = threading.Thread(target=invoke)
                thread.start()
                thread.join()

    class Collection:
        def async_add_change_set_listener(self, listener):
            callbacks["person"] = listener
            return lambda: None

        async def notify_changes(self):
            await asyncio.gather(callbacks["person"](object()))

    class Runtime:
        active_composition = None
        stored_composition = None
        writer_host = SimpleNamespace(listen_outcome=lambda _callback: lambda: None)

        async def commit_system_reconciliation(self, current, _ha, **_kwargs):
            calls.append(current)

    collection = Collection()
    hass = SimpleNamespace(
        bus=Bus(),
        data={"person": (collection,)},
        states=SimpleNamespace(get=lambda entity_id: states.get(entity_id)),
    )
    monkeypatch.setattr(subject, "_person_collections", lambda _data: (collection,))
    monkeypatch.setattr(subject, "snapshot_inventory", lambda _hass, _prior: snapshots[-1])
    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    monkeypatch.setattr(
        subject,
        "import_module",
        lambda _name: SimpleNamespace(
            EVENT_AREA_REGISTRY_UPDATED="area_changed",
            EVENT_FLOOR_REGISTRY_UPDATED="floor_changed",
            EVENT_DEVICE_REGISTRY_UPDATED="device_changed",
            EVENT_ENTITY_REGISTRY_UPDATED="entity_changed",
            EVENT_STATE_CHANGED="state_changed",
        ),
    )
    reconciler = subject.HAInventoryReconciler(hass, Runtime(), SimpleNamespace())
    reconciler.start()
    await reconciler._task
    snapshots.append(
        HaInventorySnapshot(areas=(("kitchen", None), ("study", None)), entities=(row,))
    )
    await hass.bus.fire("area_changed", object())
    await reconciler._task
    snapshots.append(
        HaInventorySnapshot(
            areas=(("kitchen", None), ("study", None), ("hall", None)), entities=(row,)
        )
    )
    await collection.notify_changes()
    assert reconciler.snapshot == snapshots[-1]
    if reconciler._task is not None:
        await reconciler._task
    states[row.entity_id] = SimpleNamespace(state="on", attributes={})
    await hass.bus.fire("state_changed", SimpleNamespace(data={"entity_id": row.entity_id}))
    if reconciler._task is not None:
        await reconciler._task
    assert not errors
    assert calls[:3] == snapshots
    assert calls[-1].entities[0].is_group is False
    assert loop is asyncio.get_running_loop()
    await reconciler.aclose()


@pytest.mark.spec("CA4-254/S2")
@pytest.mark.asyncio
async def test_state_lookup_skips_scan_and_unchanged_snapshot(monkeypatch):
    row = HaEntityRecord(
        "sensor.kitchen", None, None, "sensor", False, False, None, None, None, None, False
    )
    snapshot = HaInventorySnapshot(entities=(row,))
    reconciler = subject.HAInventoryReconciler(
        SimpleNamespace(
            states=SimpleNamespace(get=lambda _id: SimpleNamespace(state="on", attributes={}))
        ),
        SimpleNamespace(),
        SimpleNamespace(),
    )
    reconciler.snapshot = snapshot
    reconciler._entity_index = {row.entity_id: row}

    class NoScan(tuple):
        def __iter__(self):
            raise AssertionError("state event scanned inventory")

    object.__setattr__(snapshot, "entities", NoScan((row,)))
    reconciler._state_changed(SimpleNamespace(data={"entity_id": "sensor.other"}))
    reconciler._state_changed(SimpleNamespace(data={"entity_id": row.entity_id}))
    assert reconciler.snapshot is snapshot


@pytest.mark.spec("CA4-254/S4")
@pytest.mark.asyncio
async def test_unexpected_commit_error_allows_later_change(monkeypatch, caplog):
    inventory = HaInventorySnapshot(areas=(("kitchen", None),))
    attempts = []

    class Runtime:
        active_composition = None

        async def commit_system_reconciliation(self, current, _ha, **_kwargs):
            attempts.append(current)
            if len(attempts) == 1:
                raise RuntimeError("unexpected commit error")

    monkeypatch.setattr(subject, "snapshot_registry_ha_with_persons", async_snapshot)
    reconciler = subject.HAInventoryReconciler(
        SimpleNamespace(), Runtime(), SimpleNamespace(release_failed_composition=lambda: None)
    )
    reconciler.snapshot = inventory
    reconciler._pending_write = True
    reconciler._changed = True
    await reconciler._run()
    assert reconciler._task is None and reconciler._pending_write
    assert "unexpected commit error" in caplog.text
    reconciler._changed = True
    reconciler._wake()
    await reconciler._task
    assert attempts == [inventory, inventory]


@pytest.mark.spec("CA4-254/S4")
@pytest.mark.asyncio
async def test_started_event_starts_inventory_on_loop(monkeypatch, tmp_path):
    const = ModuleType("homeassistant.const")
    const.EVENT_HOMEASSISTANT_STOP = "stop"
    const.EVENT_HOMEASSISTANT_STARTED = "started"
    monkeypatch.setitem(sys.modules, "homeassistant", ModuleType("homeassistant"))
    monkeypatch.setitem(sys.modules, "homeassistant.const", const)
    listeners = {}
    starts = []

    class Inventory:
        def __init__(self, *_args):
            pass

        def start(self):
            starts.append(asyncio.get_running_loop())

    class Notifications:
        def __init__(self, *_args, **_kwargs):
            pass

        def on_configuration_reconciliation(self, _occurrence):
            pass

        async def rebuild_ready(self):
            pass

    class Health:
        def __init__(self, *_args):
            pass

        def record_write_outcome(self, _outcome):
            pass

        def rebuild(self, **_kwargs):
            pass

    class Refresh:
        def __init__(self, *_args):
            pass

        async def bootstrap(self):
            pass

    async def executor(call):
        return call()

    async def start_runtime(_path):
        return SimpleNamespace(
            stored_composition=None,
            active_composition=None,
            writer_host=SimpleNamespace(listen_outcome=lambda _callback: lambda: None),
            cycle_clock=None,
            listen_active_composition=lambda _callback: None,
            listen_configuration_reconciliation=lambda _callback: None,
            listen_reaction_authority=lambda _callback: lambda: None,
        )

    async def panel(_hass):
        pass

    async def forward(_entry, _platforms):
        pass

    for name in (
        "register_session_websocket",
        "register_info_websocket",
        "register_diagnostics_websocket",
        "register_object_websocket",
        "register_validate_edit_websocket",
        "register_preview_websocket",
        "register_apply_websocket",
        "register_reaction_governance_websocket",
        "register_panel_governance_websocket",
    ):
        monkeypatch.setattr(heima, name, lambda *_args: None)
    monkeypatch.setattr(heima, "start_ha_runtime", start_runtime)
    monkeypatch.setattr(heima, "register_panel", panel)
    monkeypatch.setattr(heima, "HAInventoryReconciler", Inventory)
    monkeypatch.setattr(heima, "HASystemHealthNotifications", Notifications)
    monkeypatch.setattr(heima, "HealthProjection", Health)
    monkeypatch.setattr(heima, "HAResourceHealthRefresh", Refresh)
    monkeypatch.setattr(heima, "load_build_identity", lambda _path: object())
    monkeypatch.setattr(heima, "load_notification_fallback_texts", lambda: {})
    monkeypatch.setattr(heima, "load_notification_templates", lambda: {})
    monkeypatch.setattr(heima, "reaction_descriptor_labels", lambda: {})
    monkeypatch.setattr(
        heima.HAControlContextIngress,
        "for_hass",
        lambda _hass: SimpleNamespace(start=lambda _hass: None),
    )
    hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda name: str(tmp_path / name)),
        async_add_executor_job=executor,
        config_entries=SimpleNamespace(async_forward_entry_setups=forward),
        bus=SimpleNamespace(
            async_listen_once=lambda name, callback: listeners.setdefault(name, callback)
        ),
        data={},
        is_running=False,
    )
    assert await heima.async_setup_entry(hass, object())
    assert not starts
    assert inspect.iscoroutinefunction(listeners["started"])
    await listeners["started"](object())
    assert starts == [asyncio.get_running_loop()]
