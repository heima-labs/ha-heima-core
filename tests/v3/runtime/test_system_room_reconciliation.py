"""System Room reconciliation commits the stored HA inventory at an exact base."""

import asyncio
import json
import sqlite3

import pytest

from custom_components.heima.v3.adapters.ha.object_websocket import _objects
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
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationKey,
    HaInventorySnapshot,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.runtime.topology_staging import Opening
from custom_components.heima.v3.storage.decode_layer2_inventory import decode_layer2_inventory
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
from tests.v3.support.successor_builders import successor_edit


def _ha_snapshot():
    return RegistryHASnapshot({}, (), frozenset(), frozenset(), {})


def _count(path):
    with sqlite3.connect(path) as connection:
        return connection.execute("SELECT count(*) FROM composed_generations_v1").fetchone()[0]


@pytest.mark.spec("CA4-254/S21")
@pytest.mark.asyncio
async def test_first_system_commit_hands_off_two_room_counts(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "two-rooms.sqlite3")
    occurrences = []
    runtime.listen_configuration_reconciliation(occurrences.append)
    try:
        manifest = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("cucina", None), ("sala", None))),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="two-areas",
        )
        assert manifest is not None
        assert len(occurrences) == 1
        assert [
            (item.object_kind, item.change, item.room_id, item.count)
            for item in occurrences[0].changes
        ] == [("room", "added", "cucina", 1), ("room", "added", "sala", 1)]
        assert occurrences[0].effective_at == manifest.effective_at
        assert (
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("cucina", None), ("sala", None))),
                _ha_snapshot(),
                base_composed_generation_id=manifest.composed_generation_id,
                operation_id="unchanged-areas",
            )
            is None
        )
        assert len(occurrences) == 1
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S11")
@pytest.mark.asyncio
async def test_exclusion_survives_reconciliation_and_restart_then_restores_answer(tmp_path):
    path = tmp_path / "exclusion.sqlite3"
    runtime = await start_ha_runtime(path)
    snapshot = HaInventorySnapshot(areas=(("living", None),))
    try:
        first = await runtime.commit_system_reconciliation(
            snapshot, _ha_snapshot(), base_composed_generation_id=None, operation_id="area"
        )
        assert first is not None
        active = runtime.active_composition
        room = active.registry.rooms.by_id["living"]
        answer_edit = successor_edit(
            "room",
            "living",
            room,
            "replace",
            {**encode_layer2_definition("room", room), "display_name": "Lounge"},
        )
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [answer_edit],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, _ha_snapshot()),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels={},
        )
        answered = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="answer",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        active = runtime.active_composition
        exclusion_edit = {
            "owner_layer": "layer2",
            "object_kind": "derivation_exclusion",
            "object_id": "ha_area:living",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {"key": {"source": "ha_area", "source_id": "living"}},
        }
        request = {
            "base_composed_generation_id": answered.composed_generation_id,
            "edits": [exclusion_edit],
        }
        decoded = decode_successor_change_set(request, active)
        assert decoded.definitions.derivation_exclusions[0].key == DerivationKey(
            "ha_area", "living"
        )
        assert [(change["object_kind"], change["operation"]) for change in decoded.changes] == [
            ("derivation_exclusion", "add"),
            ("room", "remove"),
        ]
        preview = stage_change_set_preview(
            stage_change_set(decoded, _ha_snapshot()),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=answered.composed_generation_id,
            labels={},
        )
        assert "living" not in preview.registry.rooms.by_id
        excluded = await runtime.commit_successor(
            preview,
            base_composed_generation_id=answered.composed_generation_id,
            actor_ref="admin",
            operation_id="exclude",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert "living" not in runtime.active_composition.registry.rooms.by_id
        item = _objects(runtime.active_composition, "derivation_exclusion")[0]
        assert item["object_id"] == "ha_area:living"
        with pytest.raises(StagingFailure) as duplicate:
            decode_successor_change_set(
                {
                    "base_composed_generation_id": excluded.composed_generation_id,
                    "edits": [exclusion_edit],
                },
                runtime.active_composition,
            )
        assert (duplicate.value.code, duplicate.value.field_path) == ("duplicate", "/object_id")
        assert (
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(),
                _ha_snapshot(),
                base_composed_generation_id=excluded.composed_generation_id,
                operation_id="area-leaves",
            )
            is None
        )
        assert (
            await runtime.commit_system_reconciliation(
                snapshot,
                _ha_snapshot(),
                base_composed_generation_id=excluded.composed_generation_id,
                operation_id="area-returns",
            )
            is None
        )
        assert _objects(runtime.active_composition, "derivation_exclusion")[0] == item
        after = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None), ("study", None))),
            _ha_snapshot(),
            base_composed_generation_id=excluded.composed_generation_id,
            operation_id="study",
        )
        assert after is not None
        assert "living" not in runtime.active_composition.registry.rooms.by_id
        before_bytes = runtime.active_composition.records[0].definition_bytes
        active = runtime.active_composition
        archive = read_layer2_definition_archive(active.records[0])
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                successor_edit(
                    "derivation_exclusion",
                    item["object_id"],
                    decode_layer2_inventory(archive).exclusions[0],
                    "remove",
                    None,
                )
            ],
        }
        decoded = decode_successor_change_set(request, active)
        assert [(change["object_kind"], change["operation"]) for change in decoded.changes] == [
            ("derivation_exclusion", "remove"),
            ("room", "add"),
        ]
        preview = stage_change_set_preview(
            stage_change_set(decoded, _ha_snapshot()),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=request["base_composed_generation_id"],
            labels={},
        )
        assert preview.registry.rooms.by_id["living"].display_name == "Lounge"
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
        assert staged.definition_bytes == before_bytes
        assert "living" not in staged.rooms.by_id
    finally:
        await restarted.aclose()


@pytest.mark.spec("CA4-254/S5")
@pytest.mark.asyncio
async def test_empty_first_start_and_non_derived_change_do_not_write(tmp_path):
    path = tmp_path / "no-derived-change.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        assert (
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(),
                _ha_snapshot(),
                base_composed_generation_id=None,
                operation_id="empty",
            )
            is None
        )
        assert (
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(floors=(("ground", 0),)),
                _ha_snapshot(),
                base_composed_generation_id=None,
                operation_id="floor-only",
            )
            is None
        )
        assert runtime.active_composition is None
        assert _count(path) == 0
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", "ground"),), floors=(("ground", 0),)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="room",
        )
        assert first is not None
        assert (
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(
                    areas=(("kitchen", "ground"),), floors=(("ground", 0), ("upper", 1))
                ),
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="floor-after-room",
            )
            is None
        )
        assert _count(path) == 1
        active = runtime.active_composition
        assert active is not None
        stored = decode_layer2_inventory(read_layer2_definition_archive(active.records[0]))
        assert stored.snapshot.floors == (("ground", 0),)
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S5")
@pytest.mark.asyncio
async def test_area_removal_commits_room_removal_once(tmp_path):
    path = tmp_path / "area-removal.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", None),)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="area-present",
        )
        assert first is not None
        second = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            _ha_snapshot(),
            base_composed_generation_id=first.composed_generation_id,
            operation_id="area-removed",
        )
        assert second is not None
        assert runtime.active_composition.registry.rooms.rooms == ()
        assert _count(path) == 2
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S6")
@pytest.mark.asyncio
async def test_system_commit_stales_admin_apply_and_rebased_room_references(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "system-admin-race.sqlite3")
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", None),)),
            _ha_snapshot(),
            base_composed_generation_id=None,
            operation_id="first-room",
        )
        assert first is not None
        original = runtime.active_composition
        assert original is not None
        room = original.registry.rooms.by_id["kitchen"]
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [
                successor_edit(
                    "room",
                    "kitchen",
                    room,
                    "replace",
                    {
                        **encode_layer2_definition("room", room),
                        "floor": 1,
                    },
                )
            ],
        }
        decoded = decode_successor_change_set(request, original)
        candidate = stage_change_set_preview(
            stage_change_set(decoded, _ha_snapshot()),
            active=original,
            stored_layer5=original.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels=reaction_descriptor_labels(),
        )
        second = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("kitchen", None),), floors=(("ground", 0),)),
            _ha_snapshot(),
            base_composed_generation_id=first.composed_generation_id,
            operation_id="floor-changed",
        )
        assert second is not None
        with pytest.raises(ValueError, match="base is no longer active"):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=first.composed_generation_id,
                actor_ref="admin",
                operation_id="stale-admin",
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        with pytest.raises(StagingFailure) as conflict:
            decode_successor_change_set(
                {**request, "base_composed_generation_id": second.composed_generation_id},
                runtime.active_composition,
            )
        assert (conflict.value.code, conflict.value.field_path) == (
            "conflict",
            "/expected_fingerprint",
        )
        third = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            _ha_snapshot(),
            base_composed_generation_id=second.composed_generation_id,
            operation_id="area-removed",
        )
        assert third is not None
        reference = {
            "base_composed_generation_id": third.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "opening",
                    "object_id": "window",
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": encode_layer2_definition(
                        "opening", Opening("window", "kitchen", "window")
                    ),
                }
            ],
        }
        with pytest.raises(StagingFailure) as missing:
            stage_change_set(
                decode_successor_change_set(reference, runtime.active_composition), _ha_snapshot()
            )
        assert missing.value.code == "unknown_reference"
    finally:
        await runtime.aclose()


async def _authored_opening_runtime(path):
    runtime = await start_ha_runtime(path)
    ha_snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"})
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        ha_snapshot,
        base_composed_generation_id=None,
        operation_id="first",
    )
    request = routine_change_set()
    request["base_composed_generation_id"] = first.composed_generation_id
    active = runtime.active_composition
    decoded = decode_successor_change_set(request, active)
    preview = stage_change_set_preview(
        stage_change_set(decoded, ha_snapshot),
        active=active,
        stored_layer5=active.records[3],
        base_composed_generation_id=first.composed_generation_id,
        layer5_edits=decoded.layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    admin = await runtime.commit_successor(
        preview,
        base_composed_generation_id=first.composed_generation_id,
        actor_ref="admin",
        operation_id="author",
        change_set_fingerprint=fingerprint_change_set(request),
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    return runtime, ha_snapshot, admin


async def _opening_only_runtime(path, *, areas=(("living", None),), opening=None):
    runtime = await start_ha_runtime(path)
    snapshot = _ha_snapshot()
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=areas),
        snapshot,
        base_composed_generation_id=None,
        operation_id="first",
    )
    request = {
        "base_composed_generation_id": first.composed_generation_id,
        "edits": [
            {
                "owner_layer": "layer2",
                "object_kind": "opening",
                "object_id": "window",
                "operation": "add",
                "expected_fingerprint": None,
                "payload": encode_layer2_definition(
                    "opening", opening or Opening("window", "living", "window")
                ),
            }
        ],
    }
    active = runtime.active_composition
    decoded = decode_successor_change_set(request, active)
    preview = stage_change_set_preview(
        stage_change_set(decoded, snapshot),
        active=active,
        stored_layer5=active.records[3],
        base_composed_generation_id=first.composed_generation_id,
        labels={},
    )
    admin = await runtime.commit_successor(
        preview,
        base_composed_generation_id=first.composed_generation_id,
        actor_ref="admin",
        operation_id="opening",
        change_set_fingerprint=fingerprint_change_set(request),
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    return runtime, snapshot, admin


@pytest.mark.spec("CA4-254/S8")
@pytest.mark.asyncio
async def test_two_removed_rooms_are_held_in_separate_rounds(tmp_path):
    path = tmp_path / "two-holds.sqlite3"
    runtime, snapshot, admin = await _opening_only_runtime(
        path,
        areas=(("cucina", None), ("living", None)),
        opening=Opening("window", "cucina", "window", other_side="living"),
    )
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-both",
        )
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        holds = decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
        assert tuple(hold.object_id for hold in holds) == ("cucina", "living")
        assert set(runtime.active_composition.registry.rooms.by_id) == {"cucina", "living"}
        assert _count(path) == 3
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S8")
@pytest.mark.asyncio
async def test_existing_hold_does_not_hide_later_room_change(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "successive-holds.sqlite3")
    snapshot = _ha_snapshot()
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("a", None), ("z", None))),
            snapshot,
            base_composed_generation_id=None,
            operation_id="first",
        )
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "opening",
                    "object_id": opening.opening_id,
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": encode_layer2_definition("opening", opening),
                }
                for opening in (Opening("first", "a", "window"), Opening("second", "z", "window"))
            ],
        }
        active = runtime.active_composition
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels={},
        )
        admin = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="two-openings",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        held_a = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("z", None),)),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-a",
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=held_a.composed_generation_id,
            operation_id="remove-z",
        )
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        holds = decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
        assert tuple(hold.object_id for hold in holds) == ("a", "z")
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-255/S8")
@pytest.mark.asyncio
async def test_system_reconciliation_keeps_recorded_room_floor_answer(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "answered-floor.sqlite3")
    snapshot = _ha_snapshot()
    try:
        first = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            snapshot,
            base_composed_generation_id=None,
            operation_id="first",
        )
        active = runtime.active_composition
        room = active.registry.rooms.by_id["living"]
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "room",
                    "object_id": "living",
                    "operation": "replace",
                    "expected_fingerprint": object_definition_fingerprint("room", room),
                    "payload": {**encode_layer2_definition("room", room), "floor": 2},
                }
            ],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels={},
        )
        admin = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="floor-answer",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", "upper"),), floors=(("upper", 1),)),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="ha-floor",
        )
        assert runtime.active_composition.registry.rooms.by_id["living"].floor == 2
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-255/S8")
@pytest.mark.asyncio
async def test_returned_area_ends_hold_at_recorded_floor_answer(tmp_path):
    runtime, snapshot, opening_manifest = await _opening_only_runtime(
        tmp_path / "answered-hold.sqlite3"
    )
    try:
        active = runtime.active_composition
        room = active.registry.rooms.by_id["living"]
        request = {
            "base_composed_generation_id": opening_manifest.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "room",
                    "object_id": "living",
                    "operation": "replace",
                    "expected_fingerprint": object_definition_fingerprint("room", room),
                    "payload": {**encode_layer2_definition("room", room), "floor": 2},
                }
            ],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=opening_manifest.composed_generation_id,
            labels={},
        )
        answered = await runtime.commit_successor(
            preview,
            base_composed_generation_id=opening_manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="floor-answer",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        held = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=answered.composed_generation_id,
            operation_id="area-missing",
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", "upper"),), floors=(("upper", 1),)),
            snapshot,
            base_composed_generation_id=held.composed_generation_id,
            operation_id="area-returned",
        )
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        assert not decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
        assert runtime.active_composition.registry.rooms.by_id["living"].floor == 2
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S8")
@pytest.mark.spec("CA4-255/S8")
@pytest.mark.asyncio
async def test_removed_authored_room_is_held_while_other_area_commits_and_then_returns(tmp_path):
    path = tmp_path / "held-room.sqlite3"
    runtime, ha_snapshot, admin = await _authored_opening_runtime(path)
    occurrences = []
    runtime.listen_configuration_reconciliation(occurrences.append)
    try:
        held = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("attic", None),)),
            ha_snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-area",
        )
        current = runtime.active_composition
        assert set(current.registry.rooms.by_id) == {"attic", "living"}
        assert current.registry.rooms.diagnostics[0].as_dict() == {
            "owner_layer": "layer2",
            "object_kind": "room",
            "object_id": "living",
            "field_path": "/ha_area_id",
            "code": "unknown_reference",
            "params": {"reference_kind": "ha_area"},
        }
        assert current.warnings[0].as_dict() == current.registry.rooms.diagnostics[0].as_dict()
        archive = read_layer2_definition_archive(current.records[0])
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        hold = decode_layer2_inventory(archive).holds[0]
        assert (hold.object_kind, hold.object_id, hold.cause, hold.consumers) == (
            "room",
            "living",
            "staging_error",
            (),
        )
        assert hold.held_definition == encode_layer2_definition(
            "room", current.registry.rooms.by_id["living"]
        )
        assert _count(path) == 3
        returned = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("attic", None), ("living", None))),
            ha_snapshot,
            base_composed_generation_id=held.composed_generation_id,
            operation_id="return-area",
        )
        assert returned.actor_ref == "system"
        assert [
            (item.object_kind, item.change, item.room_id, item.count)
            for item in occurrences[-1].changes
        ] == [("room", "released", "living", 1)]
        assert not decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S9")
@pytest.mark.asyncio
async def test_removing_hold_alone_reveals_opening_failure(tmp_path):
    runtime, ha_snapshot, admin = await _authored_opening_runtime(tmp_path / "remove-hold.sqlite3")
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            ha_snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-area",
        )
        assert _count(tmp_path / "remove-hold.sqlite3") == 3
        active = runtime.active_composition
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        hold = decode_layer2_inventory(read_layer2_definition_archive(active.records[0])).holds[0]
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "reconciliation_hold",
                    "object_id": "room:living",
                    "operation": "remove",
                    "expected_fingerprint": object_definition_fingerprint(
                        "reconciliation_hold", hold
                    ),
                    "payload": None,
                }
            ],
        }
        decoded = decode_successor_change_set(request, active)
        with pytest.raises(StagingFailure) as caught:
            stage_change_set(decoded, ha_snapshot)
        assert (
            caught.value.code,
            caught.value.field_path,
            caught.value.owner_layer,
            caught.value.object_kind,
            caught.value.object_id,
        ) == ("unknown_reference", "/room_id", "layer2", "opening", "window")
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S18")
@pytest.mark.asyncio
async def test_restart_restages_stored_hold_byte_identically(tmp_path):
    path = tmp_path / "restart-hold.sqlite3"
    runtime, ha_snapshot, admin = await _authored_opening_runtime(path)
    await runtime.commit_system_reconciliation(
        HaInventorySnapshot(),
        ha_snapshot,
        base_composed_generation_id=admin.composed_generation_id,
        operation_id="remove-area",
    )
    before = runtime.active_composition.records[0].definition_bytes
    await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        archive = read_layer2_definition_archive(restarted.stored_composition.layers[0])
        staged = restage_supported_layer2_archive(
            archive,
            ha_snapshot,
            core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
            unit_registry=build_initial_core_unit_registry(),
            formulas=build_core_formula_registry(),
        )
        assert staged.definition_bytes == before
        assert staged.rooms.by_id["living"].ha_area_id == "living"
    finally:
        await restarted.aclose()


@pytest.mark.spec("CA4-254/S20")
@pytest.mark.asyncio
async def test_unattributable_staging_failure_writes_nothing(tmp_path, monkeypatch):
    path = tmp_path / "unattributable.sqlite3"
    runtime = await start_ha_runtime(path)
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        _ha_snapshot(),
        base_composed_generation_id=None,
        operation_id="first",
    )
    from custom_components.heima.v3.runtime import startup_runtime

    def fail(_generation_id, _definitions, _snapshot, **_kwargs):
        raise StagingFailure("invalid_value", "/unrelated", "unrelated failure").bind(
            "layer2", "sensor", "unrelated"
        )

    monkeypatch.setattr(startup_runtime, "stage_core_registry_candidate", fail)
    try:
        with pytest.raises(StagingFailure) as caught:
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None), ("study", None))),
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="fail",
            )
        assert caught.value.object_id == "unrelated"
        assert _count(path) == 1
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S20")
@pytest.mark.asyncio
async def test_failure_after_an_attributed_hold_is_raised_without_write(tmp_path, monkeypatch):
    path = tmp_path / "second-failure.sqlite3"
    runtime = await start_ha_runtime(path)
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        _ha_snapshot(),
        base_composed_generation_id=None,
        operation_id="first",
    )
    from custom_components.heima.v3.runtime import startup_runtime

    def fail(_generation_id, definitions, _snapshot, **_kwargs):
        if definitions.reconciliation_holds:
            raise StagingFailure("unknown_reference", "/second", "second failure").bind(
                "layer2", "opening", "second"
            )
        raise StagingFailure("unknown_reference", "/first", "first failure").bind(
            "layer2", "opening", "first"
        )

    monkeypatch.setattr(startup_runtime, "stage_core_registry_candidate", fail)
    try:
        with pytest.raises(StagingFailure) as caught:
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None), ("study", None))),
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="fail",
            )
        assert (caught.value.field_path, caught.value.object_id) == ("/second", "second")
        assert _count(path) == 1
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_untyped_core_defect_propagates_without_a_hold(tmp_path, monkeypatch):
    path = tmp_path / "core-defect.sqlite3"
    runtime = await start_ha_runtime(path)
    first = await runtime.commit_system_reconciliation(
        HaInventorySnapshot(areas=(("living", None),)),
        _ha_snapshot(),
        base_composed_generation_id=None,
        operation_id="first",
    )
    from custom_components.heima.v3.runtime import startup_runtime

    def defect(_generation_id, _definitions, _snapshot, **_kwargs):
        raise ValueError("core defect")

    monkeypatch.setattr(startup_runtime, "stage_core_registry_candidate", defect)
    try:
        with pytest.raises(ValueError, match="core defect"):
            await runtime.commit_system_reconciliation(
                HaInventorySnapshot(areas=(("living", None), ("study", None))),
                _ha_snapshot(),
                base_composed_generation_id=first.composed_generation_id,
                operation_id="defect",
            )
        assert _count(path) == 1
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-255/S4")
@pytest.mark.asyncio
async def test_between_floor_window_holds_one_floor_change(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "between-floor-hold.sqlite3")
    snapshot = _ha_snapshot()
    initial = HaInventorySnapshot(
        areas=(("cucina", "ground"), ("living", "ground"), ("study", "ground")),
        floors=(("ground", 0), ("upper", 1)),
    )
    try:
        first = await runtime.commit_system_reconciliation(
            initial,
            snapshot,
            base_composed_generation_id=None,
            operation_id="first",
        )
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "opening",
                    "object_id": "window",
                    "operation": "add",
                    "expected_fingerprint": None,
                    "payload": encode_layer2_definition(
                        "opening", Opening("window", "cucina", "window", other_side="living")
                    ),
                }
            ],
        }
        active = runtime.active_composition
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
            labels={},
        )
        admin = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="opening",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(
                areas=(("cucina", "upper"), ("living", "ground"), ("study", "upper")),
                floors=initial.floors,
            ),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="floor-change",
        )
        rooms = runtime.active_composition.registry.rooms.by_id
        assert (rooms["cucina"].floor, rooms["living"].floor, rooms["study"].floor) == (0, 0, 1)
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        assert tuple(
            hold.object_id
            for hold in decode_layer2_inventory(
                read_layer2_definition_archive(runtime.active_composition.records[0])
            ).holds
        ) == ("cucina",)
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-255/S5")
@pytest.mark.asyncio
async def test_partial_floor_inventory_holds_opening_room_at_zero(tmp_path):
    runtime, snapshot, admin = await _authored_opening_runtime(tmp_path / "partial-floors.sqlite3")
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(
                areas=(("living", None), ("study", "upper"), ("store", None)),
                floors=(("upper", 1),),
            ),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="partial-floors",
        )
        rooms = runtime.active_composition.registry.rooms.by_id
        assert (rooms["living"].floor, rooms["study"].floor, rooms["store"].floor) == (0, 1, None)
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S9")
@pytest.mark.asyncio
async def test_opening_and_hold_remove_commit_together(tmp_path):
    runtime, snapshot, admin = await _opening_only_runtime(tmp_path / "paired-remove.sqlite3")
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-area",
        )
        active = runtime.active_composition
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        hold = decode_layer2_inventory(read_layer2_definition_archive(active.records[0])).holds[0]
        opening = active.registry.topology.by_opening_id["window"]
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "opening",
                    "object_id": "window",
                    "operation": "remove",
                    "expected_fingerprint": object_definition_fingerprint("opening", opening),
                    "payload": None,
                },
                {
                    "owner_layer": "layer2",
                    "object_kind": "reconciliation_hold",
                    "object_id": "room:living",
                    "operation": "remove",
                    "expected_fingerprint": object_definition_fingerprint(
                        "reconciliation_hold", hold
                    ),
                    "payload": None,
                },
            ],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=request["base_composed_generation_id"],
            labels={},
        )
        await runtime.commit_successor(
            preview,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="remove-both",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert "living" not in runtime.active_composition.registry.rooms.by_id
        assert not decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_exclusion_requires_held_room_remove_in_same_change_set(tmp_path):
    runtime, snapshot, admin = await _opening_only_runtime(tmp_path / "held-exclusion.sqlite3")
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="area-leaves",
        )
        active = runtime.active_composition
        hold = decode_layer2_inventory(read_layer2_definition_archive(active.records[0])).holds[0]
        base = active.producers.manifest.composed_generation_id
        exclusion = {
            "owner_layer": "layer2",
            "object_kind": "derivation_exclusion",
            "object_id": "ha_area:living",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {"key": {"source": "ha_area", "source_id": "living"}},
        }
        with pytest.raises(StagingFailure) as failure:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [exclusion]},
                active,
            )
        assert (failure.value.code, failure.value.field_path) == ("conflict", "/object_id")
        remove_hold = successor_edit("reconciliation_hold", "room:living", hold, "remove", None)
        decoded = decode_successor_change_set(
            {"base_composed_generation_id": base, "edits": [exclusion, remove_hold]},
            active,
        )
        assert decoded.definitions.reconciliation_holds == ()
        assert decoded.definitions.derivation_exclusions[0].key == DerivationKey(
            "ha_area", "living"
        )
        with pytest.raises(StagingFailure) as affected:
            stage_change_set(decoded, snapshot)
        assert (affected.value.object_kind, affected.value.object_id) == ("opening", "window")
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_held_room_replace_and_nonremove_hold_edits_reject(tmp_path):
    runtime, snapshot, admin = await _opening_only_runtime(tmp_path / "hold-edits.sqlite3")
    try:
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-area",
        )
        active = runtime.active_composition
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        hold = decode_layer2_inventory(read_layer2_definition_archive(active.records[0])).holds[0]
        room = active.registry.rooms.by_id["living"]
        base = active.producers.manifest.composed_generation_id
        room_edit = {
            "owner_layer": "layer2",
            "object_kind": "room",
            "object_id": "living",
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("room", room),
            "payload": encode_layer2_definition("room", room),
        }
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [room_edit]}, active
            )
        assert (caught.value.code, caught.value.field_path) == ("conflict", "/object_id")
        assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
            "layer2",
            "room",
            "living",
        )
        hold_edit = {
            "owner_layer": "layer2",
            "object_kind": "reconciliation_hold",
            "object_id": "room:living",
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("reconciliation_hold", hold),
            "payload": None,
        }
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [hold_edit]}, active
            )
        assert (caught.value.code, caught.value.field_path) == ("unsupported", "/operation")
        assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
            "layer2",
            "reconciliation_hold",
            "room:living",
        )
        hold_edit["operation"] = "remove"
        hold_edit["object_id"] = "room:absent"
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [hold_edit]}, active
            )
        assert (caught.value.code, caught.value.field_path) == ("unknown_reference", "/object_id")
        assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
            "layer2",
            "reconciliation_hold",
            "room:absent",
        )
        hold_edit["object_id"] = "room:living"
        hold_edit["expected_fingerprint"] = "stale"
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [hold_edit]}, active
            )
        assert (caught.value.code, caught.value.field_path) == ("conflict", "/expected_fingerprint")
        assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
            "layer2",
            "reconciliation_hold",
            "room:living",
        )
        hold_edit["expected_fingerprint"] = object_definition_fingerprint(
            "reconciliation_hold", hold
        )
        hold_edit["payload"] = {}
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(
                {"base_composed_generation_id": base, "edits": [hold_edit]}, active
            )
        assert (caught.value.code, caught.value.field_path) == ("invalid_value", "/payload")
        assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
            "layer2",
            "reconciliation_hold",
            "room:living",
        )
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_stored_hold_survives_when_opening_cause_disappears(tmp_path):
    runtime, snapshot, admin = await _opening_only_runtime(tmp_path / "cause-gone.sqlite3")
    try:
        held_manifest = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=admin.composed_generation_id,
            operation_id="remove-area",
        )
        active = runtime.active_composition
        opening = active.registry.topology.by_opening_id["window"]
        request = {
            "base_composed_generation_id": held_manifest.composed_generation_id,
            "edits": [
                {
                    "owner_layer": "layer2",
                    "object_kind": "opening",
                    "object_id": "window",
                    "operation": "remove",
                    "expected_fingerprint": object_definition_fingerprint("opening", opening),
                    "payload": None,
                }
            ],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, snapshot),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=held_manifest.composed_generation_id,
            labels={},
        )
        removed = await runtime.commit_successor(
            preview,
            base_composed_generation_id=held_manifest.composed_generation_id,
            actor_ref="admin",
            operation_id="remove-opening",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        await runtime.commit_system_reconciliation(
            HaInventorySnapshot(),
            snapshot,
            base_composed_generation_id=removed.composed_generation_id,
            operation_id="still-held",
        )
        from custom_components.heima.v3.storage.decode_layer2_inventory import (
            decode_layer2_inventory,
        )

        holds = decode_layer2_inventory(
            read_layer2_definition_archive(runtime.active_composition.records[0])
        ).holds
        assert tuple(hold.object_id for hold in holds) == ("living",)
    finally:
        await runtime.aclose()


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
@pytest.mark.spec("CA4-254/S16")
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
