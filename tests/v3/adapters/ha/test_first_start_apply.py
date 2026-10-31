"""First-install apply is atomic, reviewed and installs only after durable completion."""

import asyncio
from hashlib import sha256
from sqlite3 import connect
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha import (
    change_set_snapshot,
    restart_composition,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview as stage_first_start_preview,
)
from custom_components.heima.v3.storage.read_composed_generation import (
    read_latest_composed_generation,
)
from tests.v3.adapters.ha.test_first_start_change_set import (
    _change_set,
    _physical_room_and_casa_change_set,
    _physical_room_change_set,
    _routine_change_set,
    _stage_routine,
    _states,
    stage_first_start_change_set,
)


@pytest.mark.asyncio
async def test_direct_routine_preview_commit_and_restart_are_identical(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    preview = _stage_routine(_routine_change_set())
    runtime = await start_ha_runtime(path)
    try:
        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="admin-1",
            operation_id="op-routine",
            change_set_fingerprint="routine-edit-set",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition is not None
        assert runtime.active_composition.records[3].definition_bytes == preview.records[3].definition_bytes
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), restarted
        )
        assert restarted.active_composition is not None
        assert restarted.active_composition.producers.manifest == manifest
        assert restarted.active_composition.records[3].definition_bytes == preview.records[3].definition_bytes
    finally:
        await restarted.aclose()


def _preview():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "room_id": "living",
            "ha_area_id": None,
            "display_name": "Living",
            "floor": 0,
            "enclosure": "interior",
        },
    }
    registry = stage_first_start_change_set(
        {"base_composed_generation_id": None, "edits": [edit]},
        area_names={},
        states=SimpleNamespace(get=lambda _entity_id: None),
    )
    return stage_first_start_preview(registry)


@pytest.mark.asyncio
async def test_apply_checks_reviewed_fingerprint_before_sql_and_installs_after_commit(
    tmp_path,
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        preview = _preview()
        with pytest.raises(ValueError, match="fingerprint"):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-1",
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint="wrong",
            )
        assert runtime.active_composition is None
        with connect(path) as connection:
            connection.execute("BEGIN")
            assert read_latest_composed_generation(connection) is None

        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="admin-1",
            operation_id="op-1",
            change_set_fingerprint="edit-set-1",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition is not None
        assert runtime.active_composition.producers.manifest == manifest
        assert manifest.actor_ref == "admin-1"
        assert (
            manifest.composed_generation_id
            == "composed-" + sha256(canonical_json_bytes("op-1")).hexdigest()
        )
        with connect(path) as connection:
            connection.execute("BEGIN")
            stored = read_latest_composed_generation(connection)
            assert stored is not None
            assert stored.manifest == manifest

        assert (
            runtime.replay_first_start(
                "op-1", "edit-set-1", "admin-1", preview.impact.fingerprint
            )
            == manifest
        )
        assert (
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-1",
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
            == manifest
        )
        with pytest.raises(ValueError, match="Operation id was already used"):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-1",
                change_set_fingerprint="different",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
        with pytest.raises(ValueError, match="base is no longer active"):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-2",
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("actor, operation", [("", "op-1"), ("admin-1", "")])
async def test_apply_requires_actor_and_operation_before_write(
    tmp_path, actor, operation
):
    runtime = await start_ha_runtime(tmp_path / "heima.sqlite3")
    try:
        with pytest.raises(ValueError, match="authenticated actor and operation id"):
            await runtime.commit_first_start(
                _preview(),
                actor_ref=actor,
                operation_id=operation,
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint=None,
            )
        assert runtime.active_composition is None
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_apply_installs_completed_commit_before_rethrow(
    tmp_path, monkeypatch
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    preview = _preview()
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
    try:
        with pytest.raises(asyncio.CancelledError):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-cancelled",
                change_set_fingerprint="edit-set-cancelled",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
        assert calls == 2
        assert runtime.active_composition is not None
        manifest = runtime.active_composition.producers.manifest
        with connect(path) as connection:
            connection.execute("BEGIN")
            stored = read_latest_composed_generation(connection)
            assert stored is not None
            assert stored.manifest == manifest
        assert (
            runtime.replay_first_start(
                "op-cancelled",
                "edit-set-cancelled",
                "admin-1",
                preview.impact.fingerprint,
            )
            == manifest
        )
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change_set",
    (_change_set, _physical_room_change_set, _physical_room_and_casa_change_set),
)
async def test_restart_restages_manifest_before_exposing_active_generation(
    tmp_path, monkeypatch, change_set
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    preview = stage_first_start_preview(
        stage_first_start_change_set(change_set(), area_names={}, states=_states())
    )
    try:
        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="admin-1",
            operation_id="op-restart",
            change_set_fingerprint="edit-set-1",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.stored_composition is not None
        assert restarted.active_composition is None
        area_registry = SimpleNamespace(
            async_get=lambda _hass: SimpleNamespace(areas={})
        )
        monkeypatch.setattr(
            change_set_snapshot, "import_module", lambda _name: area_registry
        )
        hass = SimpleNamespace(states=_states())
        await restart_composition.restage_first_start_composition(hass, restarted)
        assert restarted.active_composition is not None
        assert restarted.active_composition.producers.manifest == manifest
        assert restarted.active_composition.registry.sensors.by_id[
            "motion"
        ].fact_type == ("occupancy.evidence.motion.motion")
        assert restarted.active_composition.registry.actuators.by_id[
            "lamp"
        ].entity_id == ("light.lamp")
        assert len(restarted.active_composition.semantic.state_claims) == (
            2
            if change_set is _physical_room_and_casa_change_set
            else 1
            if change_set is _physical_room_change_set
            else 0
        )
    finally:
        await restarted.aclose()
