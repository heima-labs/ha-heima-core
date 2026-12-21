"""System Room reconciliation commits the stored HA inventory at an exact base."""

import asyncio
import json
import sqlite3

import pytest

from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.runtime.actuator_staging import INITIAL_CORE_CHANNEL_BINDINGS
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_core_formula_registry,
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import HaInventorySnapshot
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    SystemComposedGenerationWrite,
)
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_recovery_targets,
)
from tests.v3.storage.test_sqlite_recovery_checkpoint import make_prepared
from tests.v3.support.first_start_builders import routine_change_set
from tests.v3.support.occupancy_builders import numeric_sensor_edit
from tests.v3.support.registry_solar_candidate import build_definitions, build_snapshot


def _ha_snapshot():
    return RegistryHASnapshot({}, (), frozenset(), frozenset(), {})


def _count(path):
    with sqlite3.connect(path) as connection:
        return connection.execute("SELECT count(*) FROM composed_generations_v1").fetchone()[0]


@pytest.mark.spec("CA4-255/S1")
@pytest.mark.spec("CA4-254/S19")
@pytest.mark.asyncio
async def test_first_system_commit_stores_five_areas_under_system_actor(tmp_path):
    path = tmp_path / "system-rooms.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        areas = ("bed", "hall", "kitchen", "living", "store")
        manifest = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=tuple((area, None) for area in areas)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="first-inventory",
        )
        assert manifest.actor_ref == "system"
        assert manifest.previous_composed_generation_id is None
        assert (
            tuple(room.room_id for room in runtime.active_composition.registry.rooms.rooms) == areas
        )
        assert all(room.floor == 0 for room in runtime.active_composition.registry.rooms.rooms)
        assert _count(path) == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM reaction_authority_transitions_v1"
            ).fetchone() == (0,)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_stale_base_and_restage_mismatch_reject_without_write(tmp_path):
    path = tmp_path / "system-fence.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        snapshot = HaInventorySnapshot(areas=(("living", None),))
        first = await runtime.commit_system_reconciliation(
            snapshot, _ha_snapshot(), base_composed_generation_id=None, operation_id="first"
        )
        with pytest.raises(ValueError, match="base is no longer active"):
            await runtime.commit_system_reconciliation(
                snapshot, _ha_snapshot(), base_composed_generation_id=None, operation_id="stale"
            )
        assert _count(path) == 1
        runtime._restage_mismatches = (("reaction", "g1"),)
        with pytest.raises(ValueError, match="restage mismatch"):
            await runtime.commit_system_reconciliation(
                snapshot,
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="blocked",
            )
        assert _count(path) == 1
        assert runtime.active_composition.producers.manifest == first
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_successor_preserves_rooms_and_commits_new_area(tmp_path):
    path = tmp_path / "system-successor.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="first",
        )
        second = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None), ("study", None))),
            _ha_snapshot(),
            base_composed_generation_id=first.composed_generation_id,
            operation_id="second",
        )
        assert second.actor_ref == "system"
        assert second.previous_composed_generation_id == first.composed_generation_id
        assert second.composed_generation_id != first.composed_generation_id
        assert runtime.active_composition.producers.manifest == second
        assert second.composed_generation_id.startswith("composed-")
        assert runtime.active_composition.records[0].ref.generation_id.startswith("layer2-")
        assert tuple(runtime.active_composition.registry.rooms.by_id) == ("living", "study")
        assert _count(path) == 2
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_successor_preserves_authored_declarations_and_reactions(tmp_path):
    path = tmp_path / "system-authored.sqlite3"
    runtime = await start_ha_runtime(path)
    ha_snapshot = RegistryHASnapshot(
        {},
        (),
        frozenset(),
        frozenset(),
        {"light.lamp": "Lamp"},
        {"sensor.illuminance": "lx"},
    )
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            ha_snapshot,
            base_composed_generation_id=None,
            operation_id="first",
        )
        request = routine_change_set()
        request["base_composed_generation_id"] = first.composed_generation_id
        request["edits"].append(
            numeric_sensor_edit(
                "illuminance",
                {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None},
            )
        )
        request["edits"].append(
            {
                "owner_layer": "layer6",
                "object_kind": "recipient",
                "object_id": "administrator",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": {
                    "recipient_id": "administrator",
                    "ha_person_id": None,
                    "endpoints": [],
                    "administrator": True,
                },
            }
        )
        request["edits"].sort(
            key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
        )
        active = runtime.active_composition
        assert active is not None
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, ha_snapshot),
            active=active,
            stored_layer5=active.records[3],
            stored_layer6=active.records[4],
            base_composed_generation_id=first.composed_generation_id,
            layer5_edits=decoded.layer5_edits,
            layer6_edits=decoded.layer6_edits,
            labels=reaction_descriptor_labels(),
        )
        admin = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="admin",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        authored = runtime.active_composition
        assert authored is not None
        layer5 = authored.records[3]
        layer6 = authored.records[4]
        labels = authored.labels
        runtime._current_invalidated = frozenset({"layer5:living_lights"})
        stale = RecoveryTargetSnapshot(
            "obsolete",
            "on_off",
            "light.obsolete",
            "light.state.v1",
            (
                RecoveryFacetBaseline(
                    "on",
                    "true",
                    EvidenceInstant("2026-10-22T12:00:00.000000+00:00"),
                    "direct",
                    None,
                    None,
                    "admin_command",
                ),
            ),
            "reconcile",
            "old-fingerprint",
        )
        with sqlite3.connect(path) as connection:
            connection.execute("BEGIN")
            ReplaceCriticalCheckpointEntries(
                EvidenceInstant("2026-10-22T12:00:00.000000+00:00"),
                make_prepared((), {}),
                prepare_recovery_targets((stale,)),
            )(connection)
        system = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None), ("study", None))),
            ha_snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="third",
        )
        current = runtime.active_composition
        assert current is not None
        assert current.producers.manifest == system
        assert current.labels == labels
        assert "layer5:living_lights" in current.current_invalidated
        assert current.records[3].definition_bytes == layer5.definition_bytes
        assert current.records[3].ref == layer5.ref
        assert current.records[4].definition_bytes == layer6.definition_bytes
        assert current.records[4].ref == layer6.ref
        assert "living_lights" in {
            item["reaction_id"] for item in json.loads(layer5.definition_bytes)["definitions"]
        }
        assert "motion" in current.registry.sensors.by_id
        assert "lamp" in current.registry.actuators.by_id
        assert tuple(current.registry.rooms.by_id) == ("living", "study")
        assert _count(path) == 3
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM recovery_checkpoint_targets_v1"
            ).fetchone() == (0,)
            assert connection.execute(
                "SELECT count(*) FROM reaction_authority_transitions_v1 "
                "WHERE reaction_id='living_lights' AND actor_ref='system'"
            ).fetchone() == (1,)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_commit_rejects_unrestaged_stored_base(tmp_path):
    path = tmp_path / "system-unrestaged.sqlite3"
    first_runtime = await start_ha_runtime(path)
    await first_runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        _ha_snapshot(),
        base_composed_generation_id=None,
        operation_id="first",
    )
    await first_runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        with pytest.raises(ValueError, match="base is no longer active"):
            await restarted.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None),)),
                _ha_snapshot(),
                base_composed_generation_id=None,
                operation_id="second",
            )
        assert _count(path) == 1
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_system_commit_uses_core_units_for_solar_snapshot(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "system-solar.sqlite3")
    try:
        ha_snapshot = RegistryHASnapshot(
            {},
            (),
            frozenset(),
            frozenset(),
            {},
            solar_observer_location_fingerprint="observer",
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            ha_snapshot,
            base_composed_generation_id=None,
            operation_id="solar",
        )
        assert runtime.active_composition is not None
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_commit_restages_authored_solar_fusion(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "system-solar-fusion.sqlite3")
    ha_snapshot = build_snapshot()
    inventory = HaInventorySnapshot(areas=(("living", None),))
    try:
        first = await runtime.commit_system_reconciliation(
            inventory, ha_snapshot, base_composed_generation_id=None, operation_id="first"
        )
        definitions = build_definitions()
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": kind,
                    "object_id": object_id,
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": encode_layer2_definition(kind, definition),
                }
                for kind, object_id, definition in (
                    ("fusion_rule", "solar", definitions.fusions[0]),
                    ("opening", "window", definitions.openings[0]),
                )
            ],
        }
        active = runtime.active_composition
        assert active is not None
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, ha_snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels=reaction_descriptor_labels(),
        )
        admin = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="admin",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        await runtime.commit_system_reconciliation(
            inventory,
            ha_snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="second",
        )
        assert "solar" in runtime.active_composition.registry.fusions.by_id
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_reload_error_preserves_durable_commit(tmp_path, monkeypatch):
    path = tmp_path / "system-reload-error.sqlite3"
    runtime = await start_ha_runtime(path)

    async def fail_reload():
        return RuntimeError("reload failed")

    monkeypatch.setattr(runtime, "_reload_after_commit", fail_reload)
    try:
        with pytest.raises(RuntimeError, match="reload failed"):
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None),)),
                _ha_snapshot(),
                base_composed_generation_id=None,
                operation_id="reload",
            )
        assert _count(path) == 1
        assert runtime.active_composition is not None
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_system_write_failure_keeps_active_base(tmp_path, monkeypatch):
    path = tmp_path / "system-write-failure.sqlite3"
    runtime = await start_ha_runtime(path)
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        _ha_snapshot(),
        base_composed_generation_id=None,
        operation_id="first",
    )

    def fail_write(_operation, _connection):
        raise RuntimeError("write failed")

    monkeypatch.setattr(SystemComposedGenerationWrite, "__call__", fail_write)
    try:
        with pytest.raises(RuntimeError, match="system composition commit failed"):
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None), ("study", None))),
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="second",
            )
        assert runtime.active_composition.producers.manifest == first
        assert _count(path) == 1
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_system_commit_publishes_completed_write(tmp_path, monkeypatch):
    path = tmp_path / "system-cancelled.sqlite3"
    runtime = await start_ha_runtime(path)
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
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None),)),
                _ha_snapshot(),
                base_composed_generation_id=None,
                operation_id="first",
            )
        assert calls == 3
        assert runtime.active_composition is not None
        assert runtime.active_composition.producers.manifest.actor_ref == "system"
        assert _count(path) == 1
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-255/S19")
@pytest.mark.asyncio
async def test_restart_restages_room_snapshot_and_answers_byte_identically(tmp_path):
    path = tmp_path / "system-restart.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="stored-room",
        )
        stored_bytes = runtime.active_composition.records[0].definition_bytes
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        archive = read_layer2_definition_archive(restarted.stored_composition.layers[0])
        staged = restage_supported_layer2_archive(
            archive,
            _ha_snapshot(),
            core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
            unit_registry=build_initial_core_unit_registry(),
            formulas=build_core_formula_registry(),
        )
        assert staged.definition_bytes == stored_bytes
        assert staged.rooms.by_id["living"].floor == 0
    finally:
        await restarted.aclose()
