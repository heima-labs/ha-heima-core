"""First-install apply is atomic, reviewed and installs only after durable completion."""

import asyncio
import json
import os
import shutil
from dataclasses import replace
from datetime import UTC, datetime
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
from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime import (
    bootstrap_reaction_restage,
    reaction_descriptors,
    routine_reaction_staging,
)
from custom_components.heima.v3.runtime.active_cycle_configuration import (
    build_active_cycle_configuration,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    stage_change_set,
)
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.health_projection import HealthProjection
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.layer2_record import (
    layer2_definitions,
    read_layer2_record,
    stored_state_source_units,
)
from custom_components.heima.v3.runtime.persistence_health import DurableWriteOutcome
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.routine_decision import load_routine_plans
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.zone_staging import Zone
from custom_components.heima.v3.storage.empty_layer_generation import stage_empty_layer3_generation
from custom_components.heima.v3.storage.layer_record import build_layer_record
from custom_components.heima.v3.storage.read_composed_generation import (
    StoredLayerDefinition,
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
from tests.v3.support import first_start_builders as change_set_tests
from tests.v3.support.active_cycle_writer import run_cycle
from tests.v3.support.first_start_builders import (
    decode_first_start_with_rooms,
    make_change_set,
    physical_room_and_casa_change_set,
    physical_room_change_set,
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
    stage_first_start_preview,
    stage_routine,
)
from tests.v3.support.no_bus_control import NoBusControlIngress


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S1")
async def test_direct_routine_preview_commit_and_restart_are_identical(tmp_path, monkeypatch):
    path = tmp_path / "heima.sqlite3"
    preview = stage_routine(routine_change_set())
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
            SimpleNamespace(states=sample_states()), restarted
        )
        assert restarted.active_composition is not None
        assert restarted.active_composition.producers.manifest == manifest
        assert (
            restarted.active_composition.registry.fusions.semantic_fingerprints
            == preview.registry.fusions.semantic_fingerprints
        )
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
        stage_empty_layer3_generation()
        if item["layer"] == "layer3"
        else build_layer_record("layer6", (), {}, {})
        if item["layer"] == "layer6"
        else stage_layer_record(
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
            SimpleNamespace(states=sample_states()), restarted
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
        assert "living" not in active.registry.rooms.by_id
        assert "room_occupancy.living" not in active.registry.fusions.by_id
        assert active.records[0].ref.generation_id == (
            "layer2-" + active.records[0].ref.definition_fingerprint
        )
        assert "Bootstrap invalidated layer2 fusion_rule living_physical: conflict" in caplog.text
        assert (
            "Bootstrap invalidated layer5 consumer living_lights: configuration_invalid"
            in caplog.text
        )
        assert active.records[3].ref == records[3].ref
        assert any(
            entry.layer == "layer5"
            and entry.consumer_id == "living_lights"
            and entry.classification == "breaking"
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
            authority = read_reaction_authority(connection, "living_lights")
            assert authority.authority_transition_id is not None
            assert replace(authority, authority_transition_id=None) == old_authority
    finally:
        await restarted.aclose()
    again = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), again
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
async def test_arch_s6_bootstrap_rejects_legacy_empty_layer6_archive(tmp_path, monkeypatch):
    preview = stage_routine(routine_change_set())
    legacy = {"layer": "layer6", "definitions": []}
    digest = sha256(canonical_json_bytes(legacy)).hexdigest()
    records = (
        *preview.records[:4],
        stage_layer_record(LayerGenerationRef("layer6", "layer6-" + digest, digest), legacy),
    )
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    restarted = await start_ha_runtime(path)
    try:
        with pytest.raises(ValueError, match="invalid frame"):
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S2")
async def test_bootstrap_excludes_restage_mismatch_without_write(tmp_path, monkeypatch, caplog):
    preview = stage_routine(routine_change_set())
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    with connect(path) as connection:
        authority = read_reaction_authority(connection, "living_lights")
        generation_id = connection.execute(
            "SELECT configuration_generation_id FROM reaction_configurations_v1 WHERE reaction_id = ?",
            ("living_lights",),
        ).fetchone()[0]
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    compile_member = routine_reaction_staging.validate_routine_channel_member

    def changed_member(*args, **kwargs):
        return {**compile_member(*args, **kwargs), "core_change": True}

    monkeypatch.setattr(routine_reaction_staging, "validate_routine_channel_member", changed_member)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert not load_routine_plans(active.records[3])
        assert not build_active_cycle_configuration(active).routine_plans
        assert (
            json.loads(active.records[3].definition_bytes)["guard_profiles"]
            == json.loads(preview.records[3].definition_bytes)["guard_profiles"]
        )
        assert restarted.restage_mismatch
        assert active.producers.manifest.invalidated_dependents == ()
        health = HealthProjection()
        health.rebuild(manifest_active=True, restage_mismatch=restarted.restage_mismatch)
        assert health.runtime.causes == ("stored_composition_restage_mismatch",)
        assert (
            len(
                [
                    record
                    for record in caplog.records
                    if "Bootstrap excluded mismatched" in record.message
                ]
            )
            == 1
        )
        assert "living_lights" in caplog.text
        assert generation_id in caplog.text
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
            assert read_reaction_authority(connection, "living_lights") == authority
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S3")
async def test_restage_mismatch_clears_on_later_restart(tmp_path, monkeypatch):
    preview = stage_routine(routine_change_set())
    path = tmp_path / "heima.sqlite3"
    manifest = await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    with connect(path) as connection:
        authority = read_reaction_authority(connection, "living_lights")
    compile_member = routine_reaction_staging.validate_routine_channel_member
    with monkeypatch.context() as patcher:
        patcher.setattr(
            routine_reaction_staging,
            "validate_routine_channel_member",
            lambda *args, **kwargs: {
                **compile_member(*args, **kwargs),
                "core_change": True,
            },
        )
        first = await start_ha_runtime(path)
        try:
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=sample_states()), first
            )
            assert first.restage_mismatch
        finally:
            await first.aclose()
    second = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), second
        )
        assert not second.restage_mismatch
        health = HealthProjection()
        health.activate_manifest(restage_mismatch=second.restage_mismatch)
        assert health.runtime.causes == ()
        assert health.runtime.last_occurrence is None
        assert second.active_composition is not None
        assert second.active_composition.producers.manifest == manifest
        assert [
            plan.reaction_id for plan in load_routine_plans(second.active_composition.records[3])
        ] == ["living_lights"]
        assert second.active_composition.records[3] == preview.records[3]
        with connect(path) as connection:
            assert read_reaction_authority(connection, "living_lights") == authority
    finally:
        await second.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S4")
async def test_restage_mismatch_rejects_successor_before_write(tmp_path, monkeypatch):
    preview = stage_routine(routine_change_set())
    path = tmp_path / "heima.sqlite3"
    manifest = await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    compile_member = routine_reaction_staging.validate_routine_channel_member
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        assert restarted.active_composition is not None
        with pytest.raises(ValueError, match="restage mismatch"):
            await restarted.commit_successor(
                restarted.active_composition,
                base_composed_generation_id=restarted.active_composition.producers.manifest.composed_generation_id,
                actor_ref="admin-1",
                operation_id="blocked-successor",
                change_set_fingerprint="blocked-edit",
                reviewed_fingerprint=None,
            )
        with connect(path) as connection:
            connection.execute("BEGIN")
            assert read_latest_composed_generation(connection).manifest == manifest
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S5")
async def test_excluded_delayed_reaction_schedules_and_calls_nothing(tmp_path, monkeypatch):
    preview = stage_routine(routine_change_set(maximum=120))
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    compile_member = routine_reaction_staging.validate_routine_channel_member
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    restarted = await start_ha_runtime(path)
    owner = None
    calls = []

    async def call_service(*args, **kwargs):
        calls.append((args, kwargs))

    try:
        states = sample_states()
        motion = states.get("binary_sensor.motion")
        motion.state = "on"
        motion.last_reported = datetime.now(UTC)
        states.get("binary_sensor.casa_motion").last_reported = datetime.now(UTC)
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=states), restarted
        )
        assert restarted.active_composition is not None
        owner = HAActiveCycle(
            SimpleNamespace(
                states=states,
                services=SimpleNamespace(async_call=call_service),
                loop=asyncio.get_running_loop(),
                is_running=True,
            ),
            restarted,
            restarted.active_composition,
            control=NoBusControlIngress(),
        )
        await run_cycle(owner)
        motion.state = "off"
        motion.last_reported = datetime.now(UTC)
        await run_cycle(owner)
        assert not any(
            job.owner == "layer5.delayed_action" for job in owner._scheduler.pending_jobs
        )
        assert calls == []
    finally:
        if owner is not None:
            await owner.aclose()
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S7")
async def test_new_descriptor_version_breaks_stored_reaction(tmp_path, monkeypatch, caplog):
    preview = stage_routine(routine_change_set())
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    monkeypatch.setattr(
        reaction_descriptors,
        "ROUTINE_ACTUATION_BUNDLE",
        replace(reaction_descriptors.ROUTINE_ACTUATION_BUNDLE, version="2"),
    )
    monkeypatch.setattr(
        routine_reaction_staging,
        "ROUTINE_ACTUATION_BUNDLE",
        reaction_descriptors.ROUTINE_ACTUATION_BUNDLE,
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert not restarted.restage_mismatch
        assert active.producers.manifest.actor_ref == "system"
        assert "layer5:living_lights" in active.producers.manifest.invalidated_dependents
        assert "living_lights" in caplog.text
        assert len([record for record in caplog.records if "living_lights" in record.message]) == 1
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (2,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S8")
async def test_mismatch_keeps_rejected_sensor_invalidation_in_memory(tmp_path, monkeypatch):
    request = routine_change_set()
    motion = next(edit for edit in request["edits"] if edit["object_id"] == "motion")
    spare = json.loads(json.dumps(motion))
    spare["object_id"] = "spare"
    spare["payload"]["sensor_id"] = "spare"
    spare["payload"]["binding"]["entity_id"] = "binary_sensor.spare"
    spare["payload"]["fact_type"] = "occupancy.evidence.motion.spare"
    spare["payload"]["correlation_group"] = "pir-spare"
    request["edits"].append(spare)
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    original_states = sample_states()
    spare_state = SimpleNamespace(state="off", attributes={})

    def states_with_spare():
        return SimpleNamespace(
            get=lambda entity_id: (
                spare_state
                if entity_id == "binary_sensor.spare"
                else original_states.get(entity_id)
            )
        )

    monkeypatch.setattr(change_set_tests, "sample_states", states_with_spare)
    preview = stage_routine(request)
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    stage_layer2 = restart_composition.stage_supported_layer2_archive
    first = True

    def reject_spare_once(*args, **kwargs):
        nonlocal first
        if first:
            first = False
            raise StagingFailure("unsupported", None, "Test rejection").bind(
                "layer2", "sensor", "spare"
            )
        return stage_layer2(*args, **kwargs)

    monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject_spare_once)
    compile_member = routine_reaction_staging.validate_routine_channel_member
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=states_with_spare()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert restarted.restage_mismatch
        assert "layer2:sensor:spare" in active.producers.manifest.invalidated_dependents
        assert "spare" not in active.registry.sensors.by_id
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


def _two_reaction_preview():
    request = routine_change_set()
    original = next(edit for edit in request["edits"] if edit["object_kind"] == "reaction")
    second = json.loads(json.dumps(original))
    second["object_id"] = "second_lights"
    second["payload"]["reaction_id"] = "second_lights"
    second["payload"]["display_name"] = "Second lights"
    request["edits"].append(second)
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return stage_routine(request)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S8")
async def test_rejected_reaction_and_later_mismatch_both_excluded(tmp_path, monkeypatch, caplog):
    preview = _two_reaction_preview()
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    stage_reaction = bootstrap_reaction_restage.stage_routine_reactions
    compile_member = routine_reaction_staging.validate_routine_channel_member

    def reject_first(edits, *args, **kwargs):
        if any(
            edit["object_kind"] == "reaction" and edit["object_id"] == "living_lights"
            for edit in edits
        ):
            raise StagingFailure("unsupported", None, "Test descriptor rejection")
        return stage_reaction(edits, *args, **kwargs)

    monkeypatch.setattr(bootstrap_reaction_restage, "stage_routine_reactions", reject_first)
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        active = restarted.active_composition
        assert active is not None
        assert restarted.restage_mismatch
        assert "layer5:living_lights" in active.producers.manifest.invalidated_dependents
        assert not build_active_cycle_configuration(active).routine_plans
        assert all(
            plan.reaction_id != "second_lights" for plan in load_routine_plans(active.records[3])
        )
        assert len([record for record in caplog.records if "living_lights" in record.message]) == 1
        assert len([record for record in caplog.records if "second_lights" in record.message]) == 1
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.spec("CA4-200/S2")
def test_changed_profile_generation_is_not_restage_mismatch(monkeypatch):
    preview = stage_routine(routine_change_set())
    stored = StoredLayerDefinition(preview.records[3].ref, preview.records[3].definition_bytes)
    stage_reaction = bootstrap_reaction_restage.stage_routine_reactions

    def changed_profile(*args, **kwargs):
        staged = stage_reaction(*args, **kwargs)
        archive = json.loads(staged.record.definition_bytes)
        archive["definitions"][0]["guard_profile_definition_fingerprint"] = "0" * 64
        return replace(staged, record=stage_layer_record(staged.record.ref, archive))

    monkeypatch.setattr(bootstrap_reaction_restage, "stage_routine_reactions", changed_profile)
    result = bootstrap_reaction_restage.classify_stored_reactions(
        stored,
        preview.registry,
        preview.semantic,
        preview.labels,
        invalidated=frozenset(),
        generation_ids={"living_lights": "stored-generation"},
    )
    assert result.mismatched == ()
    assert result.rejected == ()


@pytest.mark.spec("CA4-200/S3")
def test_stored_generation_and_absent_display_name_recompile_exactly():
    preview = stage_routine(routine_change_set())
    archive = json.loads(preview.records[3].definition_bytes)
    definition = archive["definitions"][0]
    definition["configuration_generation_id"] = "stored-generation"
    definition.pop("display_name")
    encoded = canonical_json_bytes(archive)
    fingerprint = sha256(encoded).hexdigest()
    stored = StoredLayerDefinition(
        LayerGenerationRef("layer5", "layer5-" + fingerprint, fingerprint), encoded
    )
    result = bootstrap_reaction_restage.classify_stored_reactions(
        stored,
        preview.registry,
        preview.semantic,
        preview.labels,
        invalidated=frozenset(),
        generation_ids={"living_lights": "stored-generation"},
    )
    assert result.mismatched == ()
    assert result.rejected == ()


@pytest.mark.parametrize("first_state", ["invalidated", "profile_changed"])
@pytest.mark.spec("CA4-200/S2")
def test_first_reaction_skip_does_not_hide_later_mismatch(monkeypatch, first_state):
    preview = _two_reaction_preview()
    stored = StoredLayerDefinition(preview.records[3].ref, preview.records[3].definition_bytes)
    stage_reaction = bootstrap_reaction_restage.stage_routine_reactions
    compile_member = routine_reaction_staging.validate_routine_channel_member
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    if first_state == "profile_changed":

        def changed_first_profile(edits, *args, **kwargs):
            staged = stage_reaction(edits, *args, **kwargs)
            if any(edit["object_id"] == "living_lights" for edit in edits):
                archive = json.loads(staged.record.definition_bytes)
                archive["definitions"][0]["guard_profile_definition_fingerprint"] = "0" * 64
                return replace(staged, record=stage_layer_record(staged.record.ref, archive))
            return staged

        monkeypatch.setattr(
            bootstrap_reaction_restage, "stage_routine_reactions", changed_first_profile
        )
    result = bootstrap_reaction_restage.classify_stored_reactions(
        stored,
        preview.registry,
        preview.semantic,
        preview.labels,
        invalidated=frozenset({"layer5:living_lights"})
        if first_state == "invalidated"
        else frozenset(),
        generation_ids={
            "living_lights": "generation-one",
            "second_lights": "generation-two",
        },
    )
    assert result.mismatched == (("second_lights", "generation-two"),)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-200/S10")
async def test_mismatch_and_failed_writes_hold_both_causes_without_manifest_attempt(
    tmp_path, monkeypatch
):
    preview = stage_routine(routine_change_set())
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, preview.records)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    compile_member = routine_reaction_staging.validate_routine_channel_member
    monkeypatch.setattr(
        routine_reaction_staging,
        "validate_routine_channel_member",
        lambda *args, **kwargs: {
            **compile_member(*args, **kwargs),
            "core_change": True,
        },
    )
    writes = 0

    def unexpected_write(_operation, _connection):
        nonlocal writes
        writes += 1
        raise RuntimeError("Composition write was attempted")

    monkeypatch.setattr(SystemComposedGenerationWrite, "__call__", unexpected_write)
    restarted = await start_ha_runtime(path)
    health = HealthProjection()
    health.record_write_outcome(DurableWriteOutcome("facts", "failed", True))
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        health.rebuild(manifest_active=True, restage_mismatch=restarted.restage_mismatch)
        assert health.runtime.causes == (
            "persistence_write_failing",
            "stored_composition_restage_mismatch",
        )
        assert writes == 0
        with connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM composed_generations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_generated_household_presence_replaced_by_untracked_core(tmp_path, monkeypatch):
    request = routine_change_set()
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
    decoded = decode_first_start_with_rooms(request)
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
        in json.loads(preview.records[0].definition_bytes)["assigned"]["resolved_execution"][
            "fusions"
        ]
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
            "where": {
                "scope": "casa",
                "room_id": None,
                "zone_id": None,
                "room_ids": None,
            },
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
    untracked_layer2 = json.loads(preview.records[0].definition_bytes)
    untracked_layer2["inputs"]["person_sources"] = []
    untracked_digest = sha256(canonical_json_bytes(untracked_layer2)).hexdigest()
    records = (
        stage_layer_record(
            LayerGenerationRef("layer2", "layer2-" + untracked_digest, untracked_digest),
            untracked_layer2,
        ),
        preview.records[1],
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
        restart_composition,
        "snapshot_registry_ha_with_persons",
        snapshot_without_trackers,
    )
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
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
    preview = stage_routine(routine_change_set())
    archive = json.loads(preview.records[0].definition_bytes)
    archive["assigned"]["resolved_execution"]["fusions"]["room_occupancy.living"] = "0" * 64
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
            SimpleNamespace(states=sample_states()), restarted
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
    preview = stage_routine(routine_change_set())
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
            SimpleNamespace(states=sample_states()), restarted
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
    records = stage_routine(routine_change_set()).records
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
                    SimpleNamespace(states=sample_states()), restarted
                )
        else:
            await restart_composition.restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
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
                SimpleNamespace(states=sample_states()), again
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
        ("layer2", "guest_stay_defaults", "guest_stay_defaults"),
    ],
)
async def test_bootstrap_only_drops_bound_layer2_object(
    tmp_path, monkeypatch, layer, kind, object_id
):
    preview = stage_routine(routine_change_set())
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
                SimpleNamespace(states=sample_states()), restarted
            )
        assert captured.value is failure
        assert restarted.active_composition is None
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "object_id"),
    [
        ("room", "living"),
        ("zone", "test_zone"),
        ("opening", "window"),
        ("person", "test_person"),
        ("sensor", "motion"),
        ("fusion_rule", "test_fusion"),
        ("actuator", "lamp"),
    ],
)
async def test_arch_s12_bound_layer2_failure_drops_object_and_bootstrap_continues(
    tmp_path, monkeypatch, kind, object_id
):
    preview = stage_routine(routine_change_set())
    raw = json.loads(preview.records[0].definition_bytes)
    added = {
        "zone": Zone("test_zone", "Test zone", frozenset({"living"})),
        "person": Person("test_person", "resident", None),
        "fusion_rule": FusionRule(
            "test_fusion",
            (FactRef("occupancy.evidence.motion.motion", Location("room", room_id="living")),),
            DirectStrategy(),
            "lab.copy",
            Location("room", room_id="living"),
        ),
    }
    if kind in added:
        raw["objects"].append(
            {
                "object_kind": kind,
                "object_id": object_id,
                "definition": encode_layer2_definition(kind, added[kind]),
                "assigned": {},
            }
        )
        raw["objects"].sort(key=lambda row: (row["object_kind"], row["object_id"]))
    if kind == "person":
        raw["inputs"]["person_sources"] = [
            {
                "ha_person_id": "test_person",
                "entity_id": "person.test_person",
                "device_tracker_count": 0,
            }
        ]
    digest = sha256(canonical_json_bytes(raw)).hexdigest()
    record = stage_layer_record(LayerGenerationRef("layer2", "layer2-" + digest, digest), raw)
    path = tmp_path / "heima.sqlite3"
    await _seed_stored_composition(path, (record, *preview.records[1:]))
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    if kind == "person":

        async def without_person(hass, *, sensors, actuators, persons, allow_missing):
            return restart_composition.snapshot_registry_ha(
                hass, sensors=sensors, actuators=actuators
            )

        monkeypatch.setattr(
            restart_composition, "snapshot_registry_ha_with_persons", without_person
        )
    original = restart_composition.stage_supported_layer2_archive
    calls = 0

    def reject_once(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise StagingFailure("conflict", None, "Rejected for test").bind(
                "layer2", kind, object_id
            )
        return original(*args, **kwargs)

    monkeypatch.setattr(restart_composition, "stage_supported_layer2_archive", reject_once)
    restarted = await start_ha_runtime(path)
    try:
        await restart_composition.restage_first_start_composition(
            SimpleNamespace(states=sample_states()), restarted
        )
        assert restarted.active_composition is not None
        assert calls >= 2
        assert (
            f"layer2:{kind}:{object_id}"
            in restarted.active_composition.producers.manifest.invalidated_dependents
        )
        if kind == "person":
            assert (
                read_layer2_record(restarted.active_composition.records[0]).frame.inputs[
                    "person_sources"
                ]
                == []
            )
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
    archive = read_layer2_record(stored.layers[0])
    definitions = layer2_definitions(
        archive, staged_source_units=stored_state_source_units(archive)
    )
    snapshot = RegistryHASnapshot(
        {room.ha_area_id: room.display_name for room in definitions.rooms if room.ha_area_id},
        tuple(
            HAPersonSource(person.ha_person_id, "person." + person.ha_person_id, 1)
            for person in definitions.persons
        ),
        frozenset(person.ha_user_id for person in definitions.persons if person.ha_user_id),
        frozenset(
            entity_id
            for source in definitions.declared_context_sources
            for entity_id in source.calendar_entity_ids
        ),
        {item.entity_id: item.display_name or item.entity_id for item in definitions.actuators},
        stored_state_source_units(archive),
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
            SimpleNamespace(states=sample_states()), runtime
        )
        active = runtime.active_composition
        assert active is not None
        assert active.producers.manifest.actor_ref == "system"
        assert "room_occupancy.cucina" in active.registry.fusions.by_id
        assert all(
            entry.classification != "breaking"
            for entry in active.impact.entries
            if entry.layer == "layer5"
        )
    finally:
        await runtime.aclose()


def _preview():
    registry = stage_first_start_change_set(
        {"base_composed_generation_id": None, "edits": []},
        area_names={"living": "Living"},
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
        assert calls == 3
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
    (make_change_set, physical_room_change_set, physical_room_and_casa_change_set),
)
async def test_restart_restages_manifest_before_exposing_active_generation(
    tmp_path, monkeypatch, change_set
):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    preview = stage_first_start_preview(
        stage_first_start_change_set(change_set(), area_names={}, states=sample_states())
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
        hass = SimpleNamespace(states=sample_states())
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
