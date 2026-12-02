"""Recipient changes commit and restage with their composed generation."""

import json
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot, restart_composition
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.layer6_recipient_staging import (
    NotificationEndpoint,
    NotificationRecipient,
    recipient_definitions,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set


def _edit(value, operation="add", expected=None):
    return {
        "owner_layer": "layer6",
        "object_kind": "recipient",
        "object_id": value.recipient_id,
        "operation": operation,
        "expected_fingerprint": expected,
        "payload": None if operation == "remove" else json.loads(json.dumps(asdict(value))),
    }


def _candidate(change_set, active=None):
    decoded = (
        decode_change_set(change_set)
        if active is None
        else decode_successor_change_set(change_set, active)
    )
    registry = stage_change_set(decoded, RegistryHASnapshot({}, (), frozenset(), frozenset(), {}))
    return stage_change_set_preview(
        registry,
        active=active,
        layer5_edits=decoded.layer5_edits,
        layer6_edits=decoded.layer6_edits,
        notify_services=frozenset({"mobile_app_phone"}),
        labels={},
        base_composed_generation_id=None
        if active is None
        else active.producers.manifest.composed_generation_id,
    )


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
    finally:
        await restarted.aclose()


def test_first_install_without_recipient_has_real_empty_layer6():
    preview = _candidate({"base_composed_generation_id": None, "edits": []})
    assert recipient_definitions(preview.records[4]) == ()
    assert json.loads(preview.records[4].definition_bytes) == {"layer": "layer6", "recipients": []}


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
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=SimpleNamespace(get=lambda _id: None), data={}), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert active.producers.manifest.previous_composed_generation_id == original
        assert active.records[4].ref == preview.records[4].ref
        assert recipient_definitions(active.records[4]) == (value,)
        assert caplog.text.count("Bootstrap kept layer6 recipient resident: unknown_reference") == 1
    finally:
        await restarted.aclose()
