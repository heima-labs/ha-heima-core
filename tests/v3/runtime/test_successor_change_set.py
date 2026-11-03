"""Post-install Room metadata and unreferenced occupancy removal use one composed base."""

import asyncio
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.adapters.ha.restart_composition import (
    restage_first_start_composition,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.registry_definition_fingerprint import (
    project_registry_definition,
)
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ConfirmedComposedGenerationWrite,
)
from tests.v3.adapters.ha.test_first_start_change_set import (
    _physical_room_change_set,
    _states,
    stage_first_start_change_set,
)


def _base():
    original = _physical_room_change_set()
    original["edits"] = [
        item for item in original["edits"] if item["object_kind"] not in ("actuator", "opening")
    ]
    return stage_change_set_preview(
        stage_first_start_change_set(original, area_names={}, states=_states())
    ), original


def _fingerprint(value):
    return sha256(canonical_json_bytes(project_registry_definition(value))).hexdigest()


def _edit(kind, object_id, previous, operation, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": operation,
        "expected_fingerprint": _fingerprint(previous),
        "payload": payload,
    }


def _stage(decoded):
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=_states()),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    return stage_change_set(decoded, snapshot)


def test_rename_stages_successor_with_stable_room_and_empty_impact():
    base, original = _base()
    room = base.registry.rooms.by_id["living"]
    payload = next(item["payload"] for item in original["edits"] if item["object_kind"] == "room")
    change_set = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [_edit("room", "living", room, "replace", {**payload, "display_name": "Lounge"})],
    }
    decoded = decode_successor_change_set(change_set, base)
    assert decoded.generation_id == "layer2-" + fingerprint_change_set(change_set)
    assert decoded.changes == (
        {
            "object_kind": "room",
            "object_id": "living",
            "operation": "replace",
            "fields": {"display_name": {"old": "Living", "new": "Lounge"}},
        },
    )
    with pytest.raises(ValueError, match="absent from the session"):
        decode_successor_change_set(change_set, base, target_edit={"object_id": "other"})
    candidate = stage_change_set_preview(
        _stage(decoded),
        stored_layer5=base.records[3],
        base_composed_generation_id=change_set["base_composed_generation_id"],
    )
    assert candidate.registry.rooms.by_id["living"].display_name == "Lounge"
    assert candidate.impact.base_composed_generation_id == change_set["base_composed_generation_id"]
    assert candidate.impact.entries == ()
    assert candidate.records[3].ref == base.records[3].ref
    with pytest.raises(ValueError, match="manifest differs"):
        stage_change_set_preview(
            _stage(decoded),
            stored_layer5=base.records[3],
            manifest=replace(candidate.producers.manifest, impact_fingerprint="stale"),
        )
    stale = {**change_set, "base_composed_generation_id": "old"}
    with pytest.raises(ValueError, match="base"):
        decode_successor_change_set(stale, base)
    wrong = {
        **change_set,
        "edits": [{**change_set["edits"][0], "expected_fingerprint": "bad"}],
    }
    with pytest.raises(ValueError, match="fingerprint"):
        decode_successor_change_set(wrong, base)


@pytest.mark.parametrize(
    ("change", "error"),
    [
        (lambda request: {**request, "unexpected": True}, "complete field"),
        (lambda request: {**request, "edits": []}, "needs edits"),
        (lambda request: {**request, "edits": "bad"}, "needs edits"),
        (lambda request: {**request, "edits": [42]}, "complete field"),
        (
            lambda request: {**request, "edits": [{**request["edits"][0], "extra": 1}]},
            "complete field",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "owner_layer": "layer5"}],
            },
            "kind",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "object_kind": "actuator"}],
            },
            "kind",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "operation": "add"}],
            },
            "operation",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "payload": None}],
            },
            "Room",
        ),
    ],
)
def test_successor_rejects_malformed_or_unsupported_edits(change, error):
    base, original = _base()
    room = base.registry.rooms.by_id["living"]
    payload = next(item["payload"] for item in original["edits"] if item["object_kind"] == "room")
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [_edit("room", "living", room, "replace", payload)],
    }
    with pytest.raises(ValueError, match=error):
        decode_successor_change_set(change(request), base)


def test_successor_requires_canonical_unique_edits_and_null_remove_payload():
    base, original = _base()
    room = base.registry.rooms.by_id["living"]
    payload = next(item["payload"] for item in original["edits"] if item["object_kind"] == "room")
    edit = _edit("room", "living", room, "replace", payload)
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit, edit],
    }
    with pytest.raises(ValueError, match="canonical unique"):
        decode_successor_change_set(request, base)
    request["edits"] = [{**edit, "operation": "remove", "payload": payload}]
    with pytest.raises(ValueError, match="null payload"):
        decode_successor_change_set(request, base)
    sensor = base.registry.sensors.by_id["motion"]
    request["edits"] = [_edit("sensor", "motion", sensor, "replace", None)]
    with pytest.raises(ValueError, match="operation"):
        decode_successor_change_set(request, base)


def test_unreferenced_room_sensor_fusion_removal_drops_room_occupancy_entity_key():
    base, _original = _base()
    edits = [
        _edit(
            "fusion_rule",
            "living_physical",
            base.registry.fusions.by_id["living_physical"],
            "remove",
            None,
        ),
        _edit("room", "living", base.registry.rooms.by_id["living"], "remove", None),
        _edit("sensor", "motion", base.registry.sensors.by_id["motion"], "remove", None),
    ]
    change_set = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits,
    }
    decoded = decode_successor_change_set(change_set, base)
    assert len(decoded.changes) == 3
    assert all(change["operation"] == "remove" for change in decoded.changes)
    removed_room = next(change for change in decoded.changes if change["object_kind"] == "room")
    assert removed_room["fields"]["display_name"] == {"old": "Living", "new": None}
    candidate = stage_change_set_preview(
        _stage(decoded),
        stored_layer5=base.records[3],
        base_composed_generation_id=change_set["base_composed_generation_id"],
    )
    assert candidate.registry.rooms.room_ids == frozenset()
    assert not candidate.semantic.state_claims
    assert candidate.impact.entries == ()


@pytest.mark.asyncio
async def test_successor_commit_is_durable_and_exact_base_is_fenced(tmp_path):
    path = tmp_path / "successor.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first, original = _base()
        initial = await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="first-start",
            change_set_fingerprint="initial-request",
            reviewed_fingerprint=first.impact.fingerprint,
        )
        active = runtime.active_composition
        assert active is not None
        room = active.registry.rooms.by_id["living"]
        payload = next(
            item["payload"] for item in original["edits"] if item["object_kind"] == "room"
        )
        change_set = {
            "base_composed_generation_id": initial.composed_generation_id,
            "edits": [
                _edit(
                    "room",
                    "living",
                    room,
                    "replace",
                    {**payload, "display_name": "Lounge"},
                )
            ],
        }
        decoded = decode_successor_change_set(change_set, active)
        candidate = stage_change_set_preview(
            _stage(decoded),
            stored_layer5=active.records[3],
            base_composed_generation_id=initial.composed_generation_id,
        )
        with pytest.raises(ValueError, match="review"):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="wrong-review",
                change_set_fingerprint="wrong-review-request",
                reviewed_fingerprint="stale",
            )
        second = await runtime.commit_successor(
            candidate,
            base_composed_generation_id=initial.composed_generation_id,
            actor_ref="admin",
            operation_id="rename-living",
            change_set_fingerprint="rename-request",
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        assert second.previous_composed_generation_id == initial.composed_generation_id
        assert runtime.active_composition.registry.rooms.by_id["living"].display_name == "Lounge"
        assert (
            runtime.replay_successor(
                "rename-living", "rename-request", "admin", candidate.impact.fingerprint
            )
            is second
        )
        assert (
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="rename-living",
                change_set_fingerprint="rename-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
            is second
        )
        with pytest.raises(ValueError, match="already used"):
            runtime.replay_successor(
                "rename-living", "other-request", "admin", candidate.impact.fingerprint
            )
        with pytest.raises(ValueError, match="base"):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="stale-operation",
                change_set_fingerprint="stale-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        with pytest.raises(ValueError, match="authenticated actor"):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="",
                operation_id="invalid-actor",
                change_set_fingerprint="invalid-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(SimpleNamespace(states=_states()), restarted)
        assert restarted.active_composition.registry.rooms.by_id["living"].display_name == "Lounge"
        assert (
            restarted.active_composition.producers.manifest.previous_composed_generation_id
            == initial.composed_generation_id
        )
    finally:
        await restarted.aclose()


async def _rename_after_first_start(runtime):
    first, original = _base()
    initial = await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="first-start",
        change_set_fingerprint="initial-request",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    active = runtime.active_composition
    room = active.registry.rooms.by_id["living"]
    payload = next(item["payload"] for item in original["edits"] if item["object_kind"] == "room")
    change_set = {
        "base_composed_generation_id": initial.composed_generation_id,
        "edits": [_edit("room", "living", room, "replace", {**payload, "display_name": "Lounge"})],
    }
    decoded = decode_successor_change_set(change_set, active)
    candidate = stage_change_set_preview(
        _stage(decoded),
        stored_layer5=active.records[3],
        base_composed_generation_id=initial.composed_generation_id,
    )
    return initial, candidate


def _cancel_first_wait(runtime, monkeypatch):
    original_wait = runtime._host.wait
    calls = 0

    async def interrupted_wait(attempt):
        nonlocal calls
        calls += 1
        completion = await original_wait(attempt)
        if calls == 1:
            raise asyncio.CancelledError
        return completion

    monkeypatch.setattr(runtime._host, "wait", interrupted_wait)
    return lambda: calls


@pytest.mark.asyncio
async def test_cancelled_successor_commit_publishes_durable_generation_before_rethrow(
    tmp_path, monkeypatch
):
    path = tmp_path / "successor.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        initial, candidate = await _rename_after_first_start(runtime)
        wait_calls = _cancel_first_wait(runtime, monkeypatch)
        with pytest.raises(asyncio.CancelledError):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="rename-cancelled",
                change_set_fingerprint="rename-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        assert wait_calls() == 2
        manifest = runtime.active_composition.producers.manifest
        assert manifest.previous_composed_generation_id == initial.composed_generation_id
        assert runtime.active_composition.registry.rooms.by_id["living"].display_name == "Lounge"
        assert (
            runtime.replay_successor(
                "rename-cancelled", "rename-request", "admin", candidate.impact.fingerprint
            )
            == manifest
        )
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.stored_composition.manifest == manifest
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_cancelled_failed_successor_commit_keeps_base_active_and_unrecorded(
    tmp_path, monkeypatch
):
    path = tmp_path / "successor.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        initial, candidate = await _rename_after_first_start(runtime)

        def failing_write(self, connection):
            raise RuntimeError("injected successor write failure")

        monkeypatch.setattr(ConfirmedComposedGenerationWrite, "__call__", failing_write)
        _cancel_first_wait(runtime, monkeypatch)
        with pytest.raises(asyncio.CancelledError):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="rename-failed",
                change_set_fingerprint="rename-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        active = runtime.active_composition
        assert active.producers.manifest.composed_generation_id == initial.composed_generation_id
        assert active.registry.rooms.by_id["living"].display_name != "Lounge"
        assert (
            runtime.replay_successor(
                "rename-failed", "rename-request", "admin", candidate.impact.fingerprint
            )
            is None
        )
    finally:
        await runtime.aclose()
