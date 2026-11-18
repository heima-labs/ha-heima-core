"""R1d: change-set level staging failures are typed; no untyped error reaches the adapters."""

import copy
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import (
    StagingFailure,
    StaleChangeSetBase,
)
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from tests.v3.live_ha.i3_prepare_composition import change_set as lab_change_set
from tests.v3.runtime.test_successor_change_set import _base, _edit

_R1_KINDS = ("room", "sensor", "actuator", "person")
_SNAPSHOT = RegistryHASnapshot(
    {},
    (HAPersonSource("p", "person.p", 0),),
    frozenset({"u"}),
    frozenset(),
    {"light.heima_v3_light": "Heima V3 light"},
)


def _first_start():
    request = lab_change_set()
    request["edits"].append(
        {
            "owner_layer": "layer2",
            "object_kind": "person",
            "object_id": "p",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {
                "ha_person_id": "p",
                "household_role": "resident",
                "ha_user_id": "u",
            },
        }
    )
    request["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    return request


def _pointers(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _pointers(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _pointers(item, f"{path}/{index}")
    if path:
        yield path


def _mutations():
    for index, edit in enumerate(_first_start()["edits"]):
        if edit["object_kind"] not in _R1_KINDS:
            continue
        for pointer in _pointers(edit["payload"]):
            for name, value in (
                ("delete", None),
                ("null", None),
                ("int", 7),
                ("empty", ""),
                ("list", []),
                ("dict", {}),
                ("bool", True),
            ):
                yield index, pointer, name, value


def _apply(payload, pointer, name, value):
    *parents, last = pointer.strip("/").split("/")
    target = payload
    for key in parents:
        target = target[int(key)] if isinstance(target, list) else target[key]
    key = int(last) if isinstance(target, list) else last
    if name == "delete":
        target.pop(key)
    else:
        target[key] = value


def test_every_r1_payload_mutation_fails_typed_and_bound():
    """Guard: from the R1 validators only StagingFailure reaches validate_edit and preview."""
    tried = 0
    for index, pointer, name, value in _mutations():
        request = _first_start()
        edit = request["edits"][index]
        _apply(edit["payload"], pointer, name, value)
        tried += 1
        try:
            stage_change_set(decode_change_set(request), _SNAPSHOT)
        except StagingFailure as failure:
            failure.bind_edit(edit)
            assert failure.owner_layer is not None, (pointer, name)
        except Exception as error:  # noqa: BLE001 - the guard reports any untyped failure
            pytest.fail(f"untyped {type(error).__name__} at {pointer} ({name}): {error}")
    assert tried > 300


def _successor(edits=None):
    base, original = _base()
    room = base.registry.rooms.by_id["living"]
    payload = next(item["payload"] for item in original["edits"] if item["object_kind"] == "room")
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits or [_edit("room", "living", room, "replace", payload)],
    }
    return base, room, payload, request


def _failure(action, code, path, identity):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    assert (failure.code, failure.field_path) == (code, path)
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == identity


@pytest.mark.parametrize("field", ["entry_threshold", "exit_threshold"])
def test_hysteresis_compiler_type_error_has_full_edit_identity(field):
    from tests.v3.runtime.test_ambient_dark_guard import _dark_change_set, _stage

    request = _dark_change_set()
    fusion = next(edit for edit in request["edits"] if edit["object_id"] == "living_dark")
    fusion["payload"]["strategy"]["configuration"][field] = "4"
    _failure(
        lambda: _stage(request),
        "invalid_value",
        "/strategy/configuration",
        ("layer2", "fusion_rule", "living_dark"),
    )


def test_successor_change_set_level_failures_have_no_object():
    base, _room, _payload, request = _successor()
    for changed, code in (
        ({**request, "extra": 1}, "required"),
        ({**request, "edits": []}, "required"),
    ):
        _failure(
            lambda changed=changed: decode_successor_change_set(changed, base),
            code,
            None,
            (None, None, None),
        )
    with pytest.raises(StaleChangeSetBase) as stale:
        decode_successor_change_set({**request, "base_composed_generation_id": "old"}, base)
    assert (stale.value.code, stale.value.owner_layer) == ("conflict", None)
    _failure(
        lambda: decode_successor_change_set(request, base, target_edit={"other": 1}),
        "unknown_reference",
        None,
        (None, None, None),
    )


@pytest.mark.parametrize(
    ("change", "code", "path"),
    [
        ({"object_kind": "opening"}, "unsupported", "/object_kind"),
        ({"operation": "add"}, "invalid_value", None),
        ({"object_id": "missing"}, "unknown_reference", "/object_id"),
        ({"expected_fingerprint": "0" * 64}, "conflict", "/expected_fingerprint"),
        ({"operation": "remove"}, "invalid_value", "/payload"),
    ],
)
def test_successor_edit_failures_are_bound_to_their_edit(change, code, path):
    base, _room, _payload, request = _successor()
    edit = {**request["edits"][0], **change}
    _failure(
        lambda: decode_successor_change_set({**request, "edits": [edit]}, base),
        code,
        path,
        (
            "layer2",
            "room" if "object_kind" not in change else "opening",
            edit["object_id"],
        ),
    )


def test_successor_order_failure_names_the_offending_edit():
    base, _room, _payload, request = _successor()
    edit = request["edits"][0]
    _failure(
        lambda: decode_successor_change_set(
            {**request, "edits": [edit, copy.deepcopy(edit)]}, base
        ),
        "duplicate",
        None,
        ("layer2", "room", "living"),
    )
    sensor = base.registry.sensors.by_id["motion"]
    removal = _edit("sensor", "motion", sensor, "remove", None)
    _failure(
        lambda: decode_successor_change_set({**request, "edits": [removal, edit]}, base),
        "duplicate",
        None,
        ("layer2", "sensor", "motion"),
    )


def test_successor_edit_with_extra_field_is_bound_to_it():
    base, _room, _payload, request = _successor()
    edit = {**request["edits"][0], "extra": 1}
    _failure(
        lambda: decode_successor_change_set({**request, "edits": [edit]}, base),
        "required",
        None,
        ("layer2", "room", "living"),
    )


def _person_hass(*, items=(), entities=(), data=True, platform="person"):
    class Collection:
        def async_items(self):
            return list(items)

    registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            entities={
                f"person.{unique_id}": SimpleNamespace(
                    domain="person",
                    platform=platform,
                    unique_id=unique_id,
                    entity_id=f"person.{unique_id}",
                )
                for unique_id in entities
            }
        )
    )
    area = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda _entity_id: None),
        data={"person": (Collection(), Collection(), object())} if data else {},
        auth=SimpleNamespace(async_get_users=None),
    )
    return hass, lambda name: registry if name.endswith("entity_registry") else area


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("hass_kwargs", "path"),
    [
        ({"data": False}, None),
        ({"items": [{"id": "p1", "device_trackers": []}]}, "/ha_person_id"),
        ({"entities": ["p1"]}, "/ha_person_id"),
        (
            {
                "items": [{"id": "p1", "device_trackers": []}],
                "entities": ["p1"],
                "platform": "x",
            },
            "/ha_person_id",
        ),
    ],
)
async def test_person_snapshot_failures_are_bound_to_the_person(monkeypatch, hass_kwargs, path):
    hass, imported = _person_hass(**hass_kwargs)
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    with pytest.raises(StagingFailure) as caught:
        await change_set_snapshot.snapshot_registry_ha_with_persons(
            hass, sensors=(), actuators=(), persons=(Person("p1", "resident", "u1"),)
        )
    failure = caught.value
    assert (failure.code, failure.field_path) == ("unknown_reference", path)
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer2",
        "person",
        "p1",
    )


@pytest.mark.asyncio
async def test_person_snapshot_keeps_the_base_snapshot_fields(monkeypatch):
    hass, imported = _person_hass(items=[{"id": "p1", "device_trackers": []}], entities=["p1"])

    async def users():
        return [SimpleNamespace(id="u1")]

    hass.auth = SimpleNamespace(async_get_users=users)
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    persons = (Person("p1", "resident", "u1"),)
    snapshot = await change_set_snapshot.snapshot_registry_ha_with_persons(
        hass, sensors=(), actuators=(), persons=persons
    )
    base = change_set_snapshot.snapshot_registry_ha(hass, sensors=(), actuators=())
    assert (
        snapshot.area_names,
        snapshot.calendar_ids,
        snapshot.actuator_entity_names,
        snapshot.sensor_state_units,
        snapshot.solar_observer_location_fingerprint,
    ) == (
        base.area_names,
        base.calendar_ids,
        base.actuator_entity_names,
        base.sensor_state_units,
        base.solar_observer_location_fingerprint,
    )
    assert snapshot.area_names is not None and snapshot.sensor_state_units is not None
