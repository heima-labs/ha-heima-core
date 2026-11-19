"""First-install apply is atomic, reviewed and installs only after durable completion."""

import asyncio
import json
import os
import shutil
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from sqlite3 import connect
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha import (
    change_set_snapshot,
    restart_composition,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.storage.decode_layer2_actuator import (
    decode_layer2_actuator_definitions,
)
from custom_components.heima.v3.storage.decode_layer2_context import (
    decode_layer2_context_definitions,
)
from custom_components.heima.v3.storage.decode_layer2_sensor_inventory import (
    archived_state_source_units,
)
from custom_components.heima.v3.storage.decode_layer2_spatial import (
    decode_layer2_spatial_definitions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import (
    read_latest_composed_generation,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    SystemComposedGenerationWrite,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_reaction_governance import (
    append_initial_reactions,
    read_reaction_authority,
)
from tests.v3.adapters.ha.test_first_start_change_set import (
    _change_set,
    _physical_room_and_casa_change_set,
    _physical_room_change_set,
    _routine_change_set,
    _stage_routine,
    _states,
    stage_first_start_change_set,
    stage_first_start_preview,
)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S1")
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
        assert (
            runtime.active_composition.records[3].definition_bytes
            == preview.records[3].definition_bytes
        )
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
        assert (
            restarted.active_composition.records[3].definition_bytes
            == preview.records[3].definition_bytes
        )
    finally:
        await restarted.aclose()
    with connect(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM composed_generations_v1").fetchone() == (1,)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S6")
async def test_old_authored_room_rule_bootstraps_as_system_upgrade(tmp_path, monkeypatch, caplog):
    fixture = json.loads(
        (Path(__file__).parents[2] / "data/ca4_200_pre_room_occupancy.json").read_text()
    )
    records = tuple(
        stage_layer_record(
            LayerGenerationRef(
                item["layer"], item["generation_id"], item["definition_fingerprint"]
            ),
            item["definition"],
        )
        for item in fixture["records"]
    )
    path = tmp_path / "heima.sqlite3"
    old_manifest = await _seed_stored_composition(path, records)
    with connect(path) as connection:
        old_authority = read_reaction_authority(connection, "living_lights")
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert (
            active.producers.manifest.previous_composed_generation_id
            == old_manifest.composed_generation_id
        )
        assert (
            "layer2:fusion_rule:living_physical" in active.producers.manifest.invalidated_dependents
        )
        assert "room_occupancy.living" in active.registry.fusions.by_id
        assert active.records[0].ref.generation_id == (
            "layer2-" + active.records[0].ref.definition_fingerprint
        )
        assert "Bootstrap invalidated layer2 fusion_rule living_physical: conflict" in caplog.text
        assert active.records[3].ref == records[3].ref
        assert any(
            entry.layer == "layer5"
            and entry.consumer_id == "living_lights"
            and entry.classification == "semantic_only"
            for entry in active.impact.entries
        )
        system_id = active.producers.manifest.composed_generation_id
        operation_id = (
            "bootstrap-"
            + sha256(
                canonical_json_bytes(
                    (
                        old_manifest.composed_generation_id,
                        tuple(record.ref for record in active.records),
                    )
                )
            ).hexdigest()
        )
        assert system_id == "composed-" + sha256(canonical_json_bytes(operation_id)).hexdigest()
        with connect(path) as connection:
            assert read_reaction_authority(connection, "living_lights") == old_authority
    finally:
        await restarted.aclose()
    again = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), again
        )
        assert again.active_composition is not None
        assert again.active_composition.producers.manifest.composed_generation_id == system_id
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (2,)
    finally:
        await again.aclose()


async def _seed_stored_composition(path, records):
    impact = stage_composed_impact(None, tuple(record.ref for record in records), ())
    manifest = ComposedGenerationManifest(
        "composed-ca4-200-old",
        None,
        tuple(record.ref for record in records),
        impact.fingerprint,
        (),
        "admin-1",
        "2026-11-19T00:00:00.000000+00:00",
    )
    initialized = await start_ha_runtime(path)
    await initialized.aclose()
    with connect(path) as connection:
        connection.execute("BEGIN")
        ComposedGenerationWrite(
            manifest,
            records,
            (lambda sql: append_initial_reactions(sql, manifest, records[3]),),
        )(connection)
        connection.commit()
    return manifest


@pytest.mark.asyncio
async def test_generated_household_presence_replaced_by_untracked_core(tmp_path, monkeypatch):
    request = _routine_change_set()
    request["edits"].append(
        {
            "owner_layer": "layer2",
            "object_kind": "person",
            "object_id": "resident",
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {
                "ha_person_id": "resident",
                "household_role": "resident",
                "ha_user_id": "user",
            },
        }
    )
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    decoded = decode_change_set(request)
    snapshot = RegistryHASnapshot(
        {},
        (HAPersonSource("resident", "person.resident", 1),),
        frozenset({"user"}),
        frozenset(),
        {"light.lamp": "Lamp"},
        {"sensor.illuminance": "lx"},
    )
    preview = stage_first_start_preview(
        stage_change_set(decoded, snapshot), layer5_edits=decoded.layer5_edits
    )
    assert (
        "presence.household"
        in json.loads(preview.records[0].definition_bytes)["resolved_execution"]["fusions"]
    )
    layer4 = json.loads(preview.records[2].definition_bytes)
    presence = json.loads(json.dumps(layer4["resolved_definitions"][0]))
    presence["definition"]["resolver_id"] = "presence:casa"
    presence["definition"]["resolver_kind_id"] = "presence"
    presence["definition"]["input_bindings"] = [
        {
            "capability_id": "household",
            "origin": "layer2",
            "fact_type": "presence.household",
            "where": {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None},
        }
    ]
    layer4["resolved_definitions"].append(presence)
    layer4["archive_digest"] = sha256(
        canonical_json_bytes(layer4["resolved_definitions"])
    ).hexdigest()
    layer4_fingerprint = sha256(
        canonical_json_bytes(
            [
                [item["definition"]["resolver_id"], item["definition_fingerprint"]]
                for item in layer4["resolved_definitions"]
            ]
        )
    ).hexdigest()
    records = (
        *preview.records[:2],
        stage_layer_record(
            LayerGenerationRef("layer4", "layer4-" + layer4_fingerprint, layer4_fingerprint),
            layer4,
        ),
        *preview.records[3:],
    )
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, records)

    async def snapshot_without_trackers(*args, **kwargs):
        return replace(snapshot, person_sources=(HAPersonSource("resident", "person.resident", 0),))

    monkeypatch.setattr(
        restart_composition, "snapshot_registry_ha_with_persons", snapshot_without_trackers
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert any(
            entry.layer == "layer4"
            and entry.consumer_id == "presence:casa"
            and entry.classification == "semantic_only"
            and entry.cause == "producer replaced"
            for entry in active.impact.entries
        )
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S9")
async def test_core_generated_producer_change_writes_system_manifest(tmp_path, monkeypatch):
    preview = _stage_routine(_routine_change_set())
    archive = json.loads(preview.records[0].definition_bytes)
    archive["resolved_execution"]["fusions"]["room_occupancy.living"] = "0" * 64
    encoded = canonical_json_bytes(archive)
    digest = sha256(encoded).hexdigest()
    records = (
        stage_layer_record(LayerGenerationRef("layer2", "layer2-" + digest, digest), archive),
        *preview.records[1:],
    )
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert active.producers.manifest.invalidated_dependents == ()
        assert any(
            entry.layer == "layer5"
            and entry.consumer_id == "living_lights"
            and entry.classification == "semantic_only"
            for entry in active.impact.entries
        )
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_layer4_archive_bytes_change_with_same_reference_get_new_generation(
    tmp_path, monkeypatch
):
    preview = _stage_routine(_routine_change_set())
    archive = json.loads(preview.records[2].definition_bytes)
    archive["resolved_definitions"][0]["execution_fingerprint"] = "0" * 64
    archive["archive_digest"] = sha256(
        canonical_json_bytes(archive["resolved_definitions"])
    ).hexdigest()
    records = (
        *preview.records[:2],
        stage_layer_record(preview.records[2].ref, archive),
        *preview.records[3:],
    )
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert active.records[2].ref.generation_id == (
            "layer4-" + sha256(active.records[2].definition_bytes).hexdigest()
        )
        assert active.records[2].ref.definition_fingerprint == records[2].ref.definition_fingerprint
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("write_failures", [1, 2])
async def test_rejected_sensor_invalidates_reaction_without_producer(
    tmp_path, monkeypatch, caplog, write_failures
):
    records = _stage_routine(_routine_change_set()).records
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    original_stage = restart_composition.stage_supported_layer2_archive
    first = True

    def reject_sensor_once(*args, **kwargs):
        nonlocal first
        if first:
            first = False
            raise StagingFailure("unsupported", None, "Test rejection").bind(
                "layer2", "sensor", "motion"
            )
        return original_stage(*args, **kwargs)

    monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject_sensor_once)
    restarted = await start_ha_runtime(path)
    original_write = SystemComposedGenerationWrite.__call__
    attempts = 0
    excluded_before_retry = False

    def fail_write(operation, connection):
        nonlocal attempts, excluded_before_retry
        attempts += 1
        if attempts == 2:
            excluded_before_retry = "layer5:living_lights" in restarted.current_invalidated
        if attempts <= write_failures:
            raise RuntimeError("Test transient manifest write failure")
        return original_write(operation, connection)

    monkeypatch.setattr(SystemComposedGenerationWrite, "__call__", fail_write)
    try:
        if write_failures == 2:
            with pytest.raises(RuntimeError, match="bootstrap composed generation commit failed"):
                await restart_composition.restage_first_start_composition(
                    SimpleNamespace(states=_states()), restarted
                )
        else:
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=_states()), restarted
            )
        active = restarted.active_composition
        assert active is not None
        assert "room_occupancy.living" not in active.registry.fusions.by_id
        assert any(
            entry.layer == "layer4"
            and entry.consumer_id == "room_occupancy:living"
            and entry.classification == "breaking"
            and entry.cause == "producer missing"
            for entry in active.impact.entries
        )
        assert any(
            entry.layer == "layer5"
            and entry.consumer_id == "living_lights"
            and entry.classification == "breaking"
            for entry in active.impact.entries
        )
        assert "layer5:living_lights" in active.producers.manifest.invalidated_dependents
        assert "layer4:room_occupancy:living" in active.producers.manifest.invalidated_dependents
        assert "layer2:sensor:motion" in active.producers.manifest.invalidated_dependents
        assert "Bootstrap invalidated layer2 sensor motion: unsupported" in caplog.text
        assert (
            "Bootstrap invalidated layer5 consumer living_lights: configuration_invalid"
            in caplog.text
        )
        assert attempts == 2
        assert excluded_before_retry
        if write_failures == 1:
            assert active.producers.manifest.actor_ref == "system"
        else:
            assert "layer5:living_lights" in restarted.current_invalidated
            with connect(path) as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM composed_generations_v1"
                ).fetchone() == (1,)
    finally:
        await restarted.aclose()
    if write_failures == 1:
        again = await start_ha_runtime(path)
        try:
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=_states()), again
            )
            assert "layer5:living_lights" in again.current_invalidated
            assert again.active_composition is not None
            assert again.active_composition.producers.manifest == active.producers.manifest
        finally:
            await again.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("layer", "kind", "object_id"),
    [
        ("layer2", "fusion_rule", None),
        ("layer2", None, "living_physical"),
        ("layer5", "reaction", "living_lights"),
    ],
)
async def test_bootstrap_only_drops_bound_layer2_object(
    tmp_path, monkeypatch, layer, kind, object_id
):
    preview = _stage_routine(_routine_change_set())
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    failure = StagingFailure("conflict", None, "Test unbound failure")
    failure.owner_layer = layer
    failure.object_kind = kind
    failure.object_id = object_id

    def reject(*args, **kwargs):
        raise failure

    monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject)
    restarted = await start_ha_runtime(path)
    try:
        with pytest.raises(StagingFailure) as captured:
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=_states()), restarted
            )
        assert captured.value is failure
        assert restarted.active_composition is None
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S6")
async def test_opt_in_home_copy_restarts_offline(tmp_path, monkeypatch):
    source = os.environ.get("HEIMA_HOME_DB_COPY")
    if not source:
        pytest.skip("Set HEIMA_HOME_DB_COPY to a coherent SQLite copy")
    path = tmp_path / "home-copy.sqlite3"
    shutil.copyfile(source, path)
    with connect(path) as connection:
        connection.execute("BEGIN")
        stored = read_latest_composed_generation(connection)
    assert stored is not None
    archive = read_layer2_definition_archive(stored.layers[0])
    spatial = decode_layer2_spatial_definitions(archive)
    context = decode_layer2_context_definitions(archive)
    actuators = decode_layer2_actuator_definitions(archive)
    snapshot = RegistryHASnapshot(
        {room.ha_area_id: room.display_name for room in spatial.rooms if room.ha_area_id},
        tuple(
            HAPersonSource(person.ha_person_id, "person." + person.ha_person_id, 1)
            for person in context.persons
        ),
        frozenset(person.ha_user_id for person in context.persons if person.ha_user_id),
        frozenset(
            entity_id
            for source in context.calendar_sources
            for entity_id in source.calendar_entity_ids
        ),
        {item.entity_id: item.display_name or item.entity_id for item in actuators.actuators},
        archived_state_source_units(archive),
    )
    monkeypatch.setattr(
        restart_composition, "snapshot_registry_ha", lambda *args, **kwargs: snapshot
    )

    async def snapshot_with_persons(*args, **kwargs):
        return snapshot

    monkeypatch.setattr(
        restart_composition, "snapshot_registry_ha_with_persons", snapshot_with_persons
    )
    runtime = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=_states()), runtime
        )
        active = runtime.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert "room_occupancy.cucina" in active.registry.fusions.by_id
        assert (
            "layer2:fusion_rule:cucina_physical" in active.producers.manifest.invalidated_dependents
        )
        assert all(
            entry.classification != "breaking"
            for entry in active.impact.entries
            if entry.layer == "layer5"
        )
    finally:
        await runtime.aclose()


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
            runtime.replay_first_start("op-1", "edit-set-1", "admin-1", preview.impact.fingerprint)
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
async def test_apply_requires_actor_and_operation_before_write(tmp_path, actor, operation):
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
async def test_cancelled_apply_installs_completed_commit_before_rethrow(tmp_path, monkeypatch):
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
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
        hass = SimpleNamespace(states=_states())
        await restart_composition.restage_first_start_composition(hass, restarted)
        assert restarted.active_composition is not None
        assert restarted.active_composition.producers.manifest == manifest
        assert restarted.active_composition.registry.sensors.by_id["motion"].fact_type == (
            "occupancy.evidence.motion.motion"
        )
        assert restarted.active_composition.registry.actuators.by_id["lamp"].entity_id == (
            "light.lamp"
        )
        assert len(restarted.active_composition.semantic.state_claims) == 2
    finally:
        await restarted.aclose()
