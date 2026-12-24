"""Recipient changes commit and restage with their composed generation."""

import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from hashlib import sha256
from sqlite3 import connect
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot, restart_composition
from custom_components.heima.v3.adapters.ha.object_websocket import _objects
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import LayerGenerationRef
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    Layer6Generation,
    NotificationEndpoint,
    NotificationRecipient,
    recipient_definitions,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.support.first_start_builders import physical_room_and_casa_change_set
from tests.v3.support.person_hass import person_hass
from tests.v3.support.recipient_builders import recipient_candidate as _candidate


def _edit(value, operation="add", expected=None):
    return {
        "owner_layer": "layer6",
        "object_kind": "recipient",
        "object_id": value.recipient_id,
        "operation": operation,
        "expected_fingerprint": expected,
        "payload": None if operation == "remove" else json.loads(json.dumps(asdict(value))),
    }


@pytest.mark.parametrize(
    ("change", "code", "path"),
    [
        ("missing", "required", "/ha_person_id"),
        ("extra", "invalid_value", "/ha_user_id"),
        ("extra_sorted", "invalid_value", "/a_field"),
    ],
)
def test_recipient_validate_edit_reports_specific_payload_field(change, code, path):
    edit = _edit(NotificationRecipient("e2e_resident", None, (), True))
    if change == "missing":
        del edit["payload"]["ha_person_id"]
    elif change == "extra":
        edit["payload"]["ha_user_id"] = "user_admin"
    else:
        edit["payload"].update({"z_field": True, "a_field": True})
    request = {"base_composed_generation_id": None, "edits": [edit]}
    with pytest.raises(StagingFailure) as failure:
        _candidate(request)
    assert (
        failure.value.code,
        failure.value.field_path,
        failure.value.owner_layer,
        failure.value.object_kind,
        failure.value.object_id,
        failure.value.params,
    ) == (code, path, "layer6", "recipient", "e2e_resident", {})


def _remove_archived_person_sources(path):
    with connect(path) as connection:
        (encoded,) = connection.execute(
            "SELECT definition_bytes FROM layer_generations_v1 WHERE layer = 'layer2'"
        ).fetchone()
        definition = json.loads(encoded)
        definition["definitions"]["$fields"].pop("person_sources", None)
        legacy_bytes = canonical_json_bytes(definition)
        legacy_digest = sha256(legacy_bytes).hexdigest()
        connection.execute(
            "UPDATE layer_generations_v1 SET definition_bytes = ?, definition_fingerprint = ? WHERE layer = 'layer2'",
            (legacy_bytes, legacy_digest),
        )
        (manifest_bytes,) = connection.execute(
            "SELECT manifest_bytes FROM composed_generations_v1 ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        manifest = json.loads(manifest_bytes)
        manifest["layers"][0]["definition_fingerprint"] = legacy_digest
        impact = stage_composed_impact(
            None, tuple(LayerGenerationRef(**ref) for ref in manifest["layers"]), ()
        )
        manifest["impact_fingerprint"] = impact.fingerprint
        connection.execute(
            "UPDATE composed_generations_v1 SET manifest_bytes = ? WHERE sequence = (SELECT MAX(sequence) FROM composed_generations_v1)",
            (canonical_json_bytes(manifest),),
        )
        connection.execute(
            "UPDATE composed_impacts_v1 SET impact_bytes = ?",
            (canonical_json_bytes(impact),),
        )
    return legacy_bytes


@pytest.mark.asyncio
async def test_first_install_replace_remove_and_restart(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    first = NotificationRecipient("installer", None, (), True)
    changed = NotificationRecipient(
        "installer", None, (NotificationEndpoint("notify.mobile_app_phone", False),), True
    )
    first_request = {"base_composed_generation_id": None, "edits": [_edit(first)]}
    preview = _candidate(first_request)
    assert preview.impact.entries == ()
    assert recipient_definitions(preview.records[4]) == (first,)
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="recipient-add",
            change_set_fingerprint="recipient-add",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        active = runtime.active_composition
        assert active is not None
        assert active.records[4].ref == preview.records[4].ref
        expected = object_definition_fingerprint("recipient", first)
        replacement = changed
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [_edit(replacement, "replace", expected)],
        }
        replacement_preview = _candidate(request, active)
        assert replacement_preview.impact.entries == ()
        assert replacement_preview.records[4].ref != preview.records[4].ref
        assert recipient_definitions(replacement_preview.records[4]) == (changed,)
        await runtime.commit_successor(
            replacement_preview,
            base_composed_generation_id=active.producers.manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="recipient-replace",
            change_set_fingerprint="recipient-replace",
            reviewed_fingerprint=replacement_preview.impact.fingerprint,
        )
        active = runtime.active_composition
        assert active is not None
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                _edit(changed, "remove", object_definition_fingerprint("recipient", changed))
            ],
        }
        removal_preview = _candidate(request, active)
        assert removal_preview.impact.entries == ()
        assert recipient_definitions(removal_preview.records[4]) == ()
        await runtime.commit_successor(
            removal_preview,
            base_composed_generation_id=active.producers.manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="recipient-remove",
            change_set_fingerprint="recipient-remove",
            reviewed_fingerprint=removal_preview.impact.fingerprint,
        )
        final_ref = runtime.active_composition.records[4].ref
    finally:
        await runtime.aclose()
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=SimpleNamespace(get=lambda _id: None)), restarted
        )
        assert restarted.active_composition is not None
        assert restarted.active_composition.records[4].ref == final_ref
        assert recipient_definitions(restarted.active_composition.records[4]) == ()
        assert (
            restarted.active_composition.records[0].definition_bytes
            == preview.records[0].definition_bytes
        )
        assert (
            "person_sources"
            not in json.loads(preview.records[0].definition_bytes)["definitions"]["$fields"]
        )
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (3,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_restart_with_absent_stored_person_keeps_source(tmp_path, monkeypatch, caplog):
    person_edit = {
        "owner_layer": "layer2",
        "object_kind": "person",
        "object_id": "p1",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": None},
    }
    decoded = decode_change_set({"base_composed_generation_id": None, "edits": [person_edit]})
    snapshot = RegistryHASnapshot(
        {}, (HAPersonSource("p1", "person.p1", 0),), frozenset(), frozenset(), {}
    )
    preview = stage_change_set_preview(stage_change_set(decoded, snapshot), labels={})
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="stored-person",
            change_set_fingerprint="stored-person",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    hass, imported = person_hass(items=[], entities=[])
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, restarted)
        registry = restarted.active_composition.registry
        assert "p1" in registry.persons.by_person_id
        assert caplog.text.count("Heima V3 Person diagnostics: ha_person_absent p1") == 1
        assert "ha_user_absent p1" not in caplog.text
        evidence = next(
            sensor
            for sensor in registry.person_producers.sensors
            if sensor.fact_type.endswith(".p1")
        )
        assessed = HASensorReader(hass.states).assess(evidence, format_instant(datetime.now(UTC)))
        assert (assessed.available, assessed.confidence) == (False, None)
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("linked_user", "users", "trackers", "diagnostic"),
    [
        ("u1", (), ("tracker.one",), "ha_user_absent"),
        ("u2", ("u1", "u2"), ("tracker.one",), "ha_user_link_changed"),
        (None, ("u1",), ("tracker.one",), "ha_user_link_changed"),
        ("u1", ("u1",), (), None),
    ],
)
async def test_restart_keeps_committed_person_source_on_ha_drift(
    tmp_path, monkeypatch, caplog, linked_user, users, trackers, diagnostic
):
    request = {
        "base_composed_generation_id": None,
        "edits": [
            {
                "owner_layer": "layer2",
                "object_kind": "person",
                "object_id": "p1",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": "u1"},
            }
        ],
    }
    decoded = decode_change_set(request)
    snapshot = RegistryHASnapshot(
        {}, (HAPersonSource("p1", "person.p1", 1),), frozenset({"u1"}), frozenset(), {}
    )
    preview = stage_change_set_preview(stage_change_set(decoded, snapshot), labels={})
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="stored-person",
            change_set_fingerprint="stored-person",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        original_rule = runtime.active_composition.registry.person_producers.household_rule
    finally:
        await runtime.aclose()
    hass, imported = person_hass(
        items=[{"id": "p1", "user_id": linked_user, "device_trackers": list(trackers)}],
        entities=["p1"],
        users=users,
    )
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, restarted)
        active = restarted.active_composition
        assert active is not None
        assert active.registry.persons.by_person_id["p1"].ha_user_id == "u1"
        assert active.registry.person_producers.household_rule == original_rule
        if diagnostic is not None:
            assert caplog.text.count(f"Heima V3 Person diagnostics: {diagnostic} p1") == 1
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("person_present", [True, False])
async def test_legacy_person_archive_upgrades_or_invalidates(
    tmp_path, monkeypatch, caplog, person_present
):
    person_edit = {
        "owner_layer": "layer2",
        "object_kind": "person",
        "object_id": "p1",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": "u1"},
    }
    decoded = decode_change_set({"base_composed_generation_id": None, "edits": [person_edit]})
    preview = stage_change_set_preview(
        stage_change_set(
            decoded,
            RegistryHASnapshot(
                {}, (HAPersonSource("p1", "person.p1", 1),), frozenset({"u1"}), frozenset(), {}
            ),
        ),
        labels={},
    )
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="legacy-person",
            change_set_fingerprint="legacy-person",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    _remove_archived_person_sources(path)
    hass, imported = person_hass(
        items=[{"id": "p1", "user_id": "u2", "device_trackers": ["tracker.one"]}]
        if person_present
        else [],
        entities=["p1"] if person_present else [],
    )
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, restarted)
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        if person_present:
            assert active.producers.manifest.invalidated_dependents == ()
            assert active.registry.persons.by_person_id["p1"].ha_user_id == "u1"
            assert caplog.text.count("ha_user_link_changed p1") == 1
            assert caplog.text.count("ha_user_absent p1") == 1
            assert (
                len(
                    json.loads(active.records[0].definition_bytes)["definitions"]["$fields"][
                        "person_sources"
                    ]
                )
                == 1
            )
        else:
            assert "layer2:person:p1" in active.producers.manifest.invalidated_dependents
            assert "Bootstrap invalidated layer2 person p1" in caplog.text
            assert "p1" not in active.registry.persons.by_person_id
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (2,)
    finally:
        await restarted.aclose()


def test_first_install_without_recipient_has_real_empty_layer6():
    preview = _candidate({"base_composed_generation_id": None, "edits": []})
    assert recipient_definitions(preview.records[4]) == ()
    assert json.loads(preview.records[4].definition_bytes) == {
        "layer": "layer6",
        "objects": [],
        "inputs": {},
        "assigned": {},
    }


def test_arch_s2_recipient_object_queries_use_record_definition():
    recipient = NotificationRecipient(
        "installer", None, (NotificationEndpoint("notify.mobile_app_phone", False),), True
    )
    preview = _candidate({"base_composed_generation_id": None, "edits": [_edit(recipient)]})
    preview = replace(
        preview,
        layer6=Layer6Generation(
            preview.layer6.generation_id, preview.layer6.definition_fingerprint, ()
        ),
    )
    listed = _objects(preview, "recipient")
    assert len(listed) == 1
    assert listed[0]["object_id"] == "installer"
    assert listed[0]["definition"] == asdict(recipient) | {
        "endpoints": [{"service": "notify.mobile_app_phone", "supports_actions": False}]
    }
    assert (
        listed[0]["fingerprint"]
        == "397f81a57d9b9226ffff7cf4d204eae62908d9c7c14744b71b5f9b0c65ce7019"
    )
    assert listed[0]["editable_fields"] is None


@pytest.mark.asyncio
async def test_arch_s6_empty_first_start_restart_keeps_one_composition(tmp_path, monkeypatch):
    path = tmp_path / "heima_v3.sqlite3"
    preview = _candidate({"base_composed_generation_id": None, "edits": []})
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="arch-empty",
            change_set_fingerprint="arch-empty",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=SimpleNamespace(get=lambda _id: None)), restarted
        )
        assert restarted.active_composition is not None
        for index in (1, 3, 4):
            assert (
                restarted.active_composition.records[index].definition_bytes
                == preview.records[index].definition_bytes
            )
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


def test_successor_sensor_edit_keeps_person_source_until_person_replace():
    person_edit = {
        "owner_layer": "layer2",
        "object_kind": "person",
        "object_id": "p1",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": None},
    }
    first = decode_change_set({"base_composed_generation_id": None, "edits": [person_edit]})
    stored_source = HAPersonSource("p1", "person.p1", 1)
    live_source = HAPersonSource("p1", "person.p1", 0)
    active = stage_change_set_preview(
        stage_change_set(
            first, RegistryHASnapshot({}, (stored_source,), frozenset(), frozenset(), {})
        ),
        labels={},
    )
    sensor_edit = next(
        edit
        for edit in physical_room_and_casa_change_set()["edits"]
        if edit["object_kind"] == "sensor" and edit["object_id"] == "casa_motion"
    )
    base = active.producers.manifest.composed_generation_id
    sensor_successor = decode_successor_change_set(
        {"base_composed_generation_id": base, "edits": [sensor_edit]}, active
    )
    staged_sensor = stage_change_set(
        sensor_successor,
        RegistryHASnapshot({}, (live_source,), frozenset(), frozenset(), {}),
    )
    assert staged_sensor.person_producers.household_rule is not None
    assert (
        json.loads(staged_sensor.definition_bytes)["definitions"]["$fields"]["person_sources"][0][
            "$fields"
        ]["device_tracker_count"]
        == 1
    )
    replacement = {
        **person_edit,
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint(
            "person", active.registry.persons.by_person_id["p1"]
        ),
    }
    person_successor = decode_successor_change_set(
        {"base_composed_generation_id": base, "edits": [replacement]}, active
    )
    staged_person = stage_change_set(
        person_successor,
        RegistryHASnapshot({}, (live_source,), frozenset(), frozenset(), {}),
    )
    assert staged_person.person_producers.household_rule is None
    assert (
        json.loads(staged_person.definition_bytes)["definitions"]["$fields"]["person_sources"][0][
            "$fields"
        ]["device_tracker_count"]
        == 0
    )


def test_change_set_still_rejects_missing_ha_user():
    decoded = decode_change_set(
        {
            "base_composed_generation_id": None,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "person",
                    "object_id": "p1",
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": {
                        "ha_person_id": "p1",
                        "household_role": "resident",
                        "ha_user_id": "u1",
                    },
                }
            ],
        }
    )
    with pytest.raises(StagingFailure) as failure:
        stage_change_set(
            decoded,
            RegistryHASnapshot(
                {}, (HAPersonSource("p1", "person.p1", 1),), frozenset(), frozenset(), {}
            ),
        )
    assert (failure.value.code, failure.value.field_path) == ("unknown_reference", "/ha_user_id")


@pytest.mark.asyncio
async def test_add_and_replace_each_restage_with_same_layer6_fingerprint(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _id: None))
    first = NotificationRecipient("installer", None, (), True)
    preview = _candidate({"base_composed_generation_id": None, "edits": [_edit(first)]})
    assert preview.impact.entries == ()
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="add",
            change_set_fingerprint="add",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    runtime = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, runtime)
        active = runtime.active_composition
        assert active is not None
        assert active.records[4].ref == preview.records[4].ref
        replacement = NotificationRecipient(
            "installer", None, (NotificationEndpoint("notify.mobile_app_phone", False),), True
        )
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                _edit(replacement, "replace", object_definition_fingerprint("recipient", first))
            ],
        }
        replaced = _candidate(request, active)
        assert replaced.impact.entries == ()
        await runtime.commit_successor(
            replaced,
            base_composed_generation_id=active.producers.manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="replace",
            change_set_fingerprint="replace",
            reviewed_fingerprint=replaced.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    runtime = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, runtime)
        assert runtime.active_composition is not None
        assert runtime.active_composition.records[4].ref == replaced.records[4].ref
        assert recipient_definitions(runtime.active_composition.records[4]) == (replacement,)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("administrator", [False, True])
@pytest.mark.spec("CA4-227/S6")
@pytest.mark.spec("CA4-227/S7")
async def test_bootstrap_keeps_recipient_of_invalidated_person(
    tmp_path, monkeypatch, caplog, administrator
):
    person_edit = {
        "owner_layer": "layer2",
        "object_kind": "person",
        "object_id": "p1",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": None},
    }
    value = NotificationRecipient("resident", "p1", (), administrator)
    request = {"base_composed_generation_id": None, "edits": [person_edit, _edit(value)]}
    decoded = decode_change_set(request)
    snapshot = RegistryHASnapshot(
        {}, (HAPersonSource("p1", "person.p1", 0),), frozenset(), frozenset(), {}
    )
    registry = stage_change_set(decoded, snapshot)
    preview = stage_change_set_preview(registry, layer6_edits=decoded.layer6_edits, labels={})
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            preview,
            actor_ref="admin",
            operation_id="person-recipient",
            change_set_fingerprint="person-recipient",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        original = runtime.active_composition.producers.manifest.composed_generation_id
    finally:
        await runtime.aclose()
    hass, imported = person_hass(items=[{"id": "p1", "device_trackers": []}], entities=["p1"])
    monkeypatch.setattr(change_set_snapshot, "import_module", imported)
    stage_layer2 = restart_composition.stage_supported_layer2_archive
    first = True

    def reject_person_once(*args, **kwargs):
        nonlocal first
        if first:
            first = False
            raise StagingFailure("unsupported", None, "Test code-upgrade rejection").bind(
                "layer2", "person", "p1"
            )
        return stage_layer2(*args, **kwargs)

    monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject_person_once)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(hass, restarted)
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert active.producers.manifest.previous_composed_generation_id == original
        assert active.records[4].ref == preview.records[4].ref
        assert recipient_definitions(active.records[4]) == (value,)
        assert caplog.text.count("Bootstrap kept layer6 recipient resident: unknown_reference") == 1
    finally:
        await restarted.aclose()
