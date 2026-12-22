"""Post-install Room metadata and unreferenced occupancy removal use one composed base."""

import asyncio
import copy
import json
import sqlite3
from dataclasses import asdict, replace
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import change_set_snapshot, change_set_websocket
from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.reaction_entities import (
    ReactionAutomationFeed,
)
from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.adapters.ha.restart_composition import (
    restage_first_start_composition,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import LayerGenerationRef
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import ActuatorDefaults
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.composed_impact import (
    validate_composed_impact_confirmation,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import HaInventorySnapshot
from custom_components.heima.v3.runtime.layer5_definition_json import (
    encode_layer5_definition,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityRequest,
)
from custom_components.heima.v3.runtime.reaction_consumer_impact import (
    compare_reaction_consumer_impacts,
)
from custom_components.heima.v3.runtime.reaction_decision_claims import (
    reaction_decision_claims,
)
from custom_components.heima.v3.runtime.registry_impact import plan_layer2_cutover
from custom_components.heima.v3.runtime.routine_reaction_staging import (
    restage_routine_reactions,
    restage_routine_reactions_with_invalidated,
    validate_routine_catalog_names,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from custom_components.heima.v3.storage.read_composed_generation import (
    StoredLayerDefinition,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ConfirmedComposedGenerationWrite,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_reaction_governance import (
    RetainedReactionRoots,
)
from tests.v3.live_ha.i3_prepare_composition import change_set as lab_change_set
from tests.v3.support.first_start_builders import (
    physical_room_change_set,
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
    stage_routine,
)
from tests.v3.support.no_bus_control import NoBusControlIngress
from tests.v3.support.successor_builders import (
    layer5_replace_reaction,
    stage_decoded_change_set,
    successor_base,
    successor_edit,
    with_admin_copy,
)


@pytest.mark.spec("CA4-193/S9")
@pytest.mark.spec("CA4-188/S1")
@pytest.mark.spec("CA4-219/S4")
@pytest.mark.asyncio
async def test_reaction_rename_preserves_configuration_authority_and_catalog(tmp_path):
    source = routine_change_set()
    first = stage_routine(source)
    path = tmp_path / "reaction-rename.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        old = json.loads(runtime.active_composition.records[3].definition_bytes)["definitions"][0]
        with sqlite3.connect(path) as connection:
            generation_id = connection.execute(
                "SELECT configuration_generation_id FROM reaction_configurations_v1"
            ).fetchone()[0]
        await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                "promote-before-rename",
                "correlation",
                "admin",
                "living_lights",
                generation_id,
                None,
            ),
            is_admin=True,
        )
        edit = _layer5_rename_reaction(runtime.active_composition, "living_lights", "Living lights")
        edit["payload"]["group_label"] = "Kitchen lights"
        request, candidate = _successor_layer5(runtime.active_composition, [edit])
        assert candidate.impact.entries == ()
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="rename",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        current = json.loads(runtime.active_composition.records[3].definition_bytes)["definitions"][
            0
        ]
        assert current["display_name"] == "Living lights"
        assert current["group_label"] == "Kitchen lights"
        assert current["configuration"] == old["configuration"]
        assert current["plan_fingerprint"] == old["plan_fingerprint"]
        assert current.get("configuration_generation_id") == old.get("configuration_generation_id")
        feed = ReactionAutomationFeed()
        feed.activate(runtime.active_composition)
        assert (
            feed.definitions["heima_v3_automation_living_lights"].reaction_display_name
            == "Living lights"
        )
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1"
            ).fetchone() == (1,)
        assert {
            reaction_id: mode
            for reaction_id, _generation, mode in (
                await runtime.frozen_reaction_authority()
            ).active_modes
        }["living_lights"] == "authorized_awaiting_household_consent"
    finally:
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        archive = json.loads(restarted.active_composition.records[3].definition_bytes)
        assert archive["definitions"][0]["display_name"] == "Living lights"
        assert archive["definitions"][0]["group_label"] == "Kitchen lights"
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


def test_reaction_name_collision_rejects_composed_and_casefolded_explicit_names():
    source = routine_change_set()
    first = stage_routine(source)
    second = _layer5_add(
        next(edit for edit in source["edits"] if edit["object_kind"] == "reaction"),
        "second_lights",
    )
    second["payload"]["display_name"] = None
    with pytest.raises(StagingFailure) as caught:
        _successor_layer5(first, [second])
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == ("duplicate", "/display_name", {}, "layer5", "reaction", "second_lights")


def test_reaction_explicit_name_cannot_match_a_stable_composed_name():
    source = routine_change_set()
    first = stage_routine(source)
    second = _layer5_add(
        next(edit for edit in source["edits"] if edit["object_kind"] == "reaction"),
        "second_lights",
    )
    second["payload"]["display_name"] = "Lighting · Living"
    with pytest.raises(StagingFailure) as caught:
        _successor_layer5(first, [second])
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
    ) == ("duplicate", "/display_name", {}, "layer5", "reaction")


def test_reaction_composed_name_has_no_explicit_length_limit():
    source = routine_change_set()
    archive = json.loads(
        stage_routine(source, area_names={"living": "x" * 64}).records[3].definition_bytes
    )
    assert archive["definitions"][0]["display_name"] is None


def test_reaction_old_archive_without_name_restages_unchanged_then_renames():
    base = stage_routine(routine_change_set())
    archive = json.loads(base.records[3].definition_bytes)
    archive["definitions"][0].pop("display_name")
    encoded = canonical_json_bytes(archive)
    digest = sha256(encoded).hexdigest()
    stored = StoredLayerDefinition(
        LayerGenerationRef("layer5", f"layer5-{digest}", digest), encoded
    )
    unchanged = restage_routine_reactions(
        stored,
        base.registry,
        base.semantic,
        reaction_descriptor_labels(),
        (),
        frozenset(),
        frozenset(),
        frozenset(),
    )
    assert unchanged.record.definition_bytes == encoded
    assert unchanged.reaction_ids == ("living_lights",)
    renamed = restage_routine_reactions(
        stored,
        base.registry,
        base.semantic,
        reaction_descriptor_labels(),
        (
            {
                "object_kind": "reaction",
                "object_id": "living_lights",
                "operation": "rename",
                "payload": {"display_name": "Living lights", "group_label": None},
            },
        ),
        frozenset(),
        frozenset(),
        frozenset({"living_lights"}),
    )
    current = json.loads(renamed.record.definition_bytes)["definitions"][0]
    assert current["display_name"] == "Living lights"
    assert current["configuration"] == archive["definitions"][0]["configuration"]
    assert current["plan_fingerprint"] == archive["definitions"][0]["plan_fingerprint"]


def test_reaction_replace_without_name_clears_catalog_name():
    source = routine_change_set()
    next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")["payload"][
        "display_name"
    ] = "Living lights"
    base = stage_routine(source)
    edit = layer5_replace_reaction(base, "living_lights")
    edit["payload"]["display_name"] = None
    _request, candidate = _successor_layer5(base, [edit])
    archive = json.loads(candidate.records[3].definition_bytes)
    assert archive["definitions"][0]["display_name"] is None
    assert (
        candidate.impact.base_composed_generation_id
        == base.producers.manifest.composed_generation_id
    )


def test_reaction_generation_survives_unrelated_layer5_add_after_revalidation():
    source = routine_change_set()
    base = stage_routine(source)
    replacement = layer5_replace_reaction(base, "living_lights")
    replaced = restage_routine_reactions(
        base.records[3],
        base.registry,
        base.semantic,
        reaction_descriptor_labels(),
        (replacement,),
        frozenset({"living_lights"}),
        frozenset(),
        frozenset(),
        prior_generation_ids={"living_lights": "prior-living_lights"},
    )
    old = json.loads(replaced.record.definition_bytes)["definitions"][0]
    extra = _layer5_add(
        next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile"),
        "extra_profile",
    )
    added = restage_routine_reactions(
        replaced.record,
        base.registry,
        base.semantic,
        reaction_descriptor_labels(),
        (extra,),
        frozenset(),
        frozenset(),
        frozenset(),
    )
    current = json.loads(added.record.definition_bytes)["definitions"][0]
    assert current["configuration_generation_id"] == old["configuration_generation_id"]


def test_reaction_explicit_names_collide_after_nfc_casefold():
    source = routine_change_set()
    source["edits"] = copy.deepcopy(source["edits"])
    first_reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    first_reaction["payload"]["display_name"] = " Café "
    source["edits"].append(_layer5_add(first_reaction, "second_lights"))
    source["edits"][-1]["payload"]["display_name"] = "CAFE\u0301"
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    with pytest.raises(StagingFailure) as caught:
        stage_routine(source)
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == ("duplicate", "/display_name", {}, "layer5", "reaction", "second_lights")


@pytest.mark.parametrize(
    ("name", "code"),
    [(" ", "required"), ("x" * 65, "out_of_range"), (7, "invalid_type")],
)
def test_reaction_display_name_validation(name, code):
    source = routine_change_set()
    next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")["payload"][
        "display_name"
    ] = name
    with pytest.raises(StagingFailure) as caught:
        stage_routine(source)
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == (code, "/display_name", "layer5", "reaction", "living_lights")
    assert caught.value.params == ({"max": 64} if code == "out_of_range" else {})


@pytest.mark.spec("CA4-219/S11")
@pytest.mark.parametrize(
    ("label", "code"),
    [
        ("", "required"),
        (" \t ", "required"),
        ("x" * 64, None),
        ("x" * 65, "out_of_range"),
        (7, "invalid_type"),
    ],
)
def test_reaction_group_label_validation(label, code):
    source = routine_change_set()
    reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["group_label"] = label
    if code is None:
        archive = json.loads(stage_routine(source).records[3].definition_bytes)
        assert archive["definitions"][0]["group_label"] == label
        assert "group_label" not in archive["definitions"][0]["configuration"]
        return
    with pytest.raises(StagingFailure) as caught:
        stage_routine(source)
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == (
        code,
        "/group_label",
        {"max": 64} if code == "out_of_range" else {},
        "layer5",
        "reaction",
        "living_lights",
    )


@settings(max_examples=20)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=64))
def test_reaction_explicit_names_are_unique_under_casefold(name):
    source = routine_change_set()
    first = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    first["payload"]["display_name"] = name
    second = _layer5_add(first, "second_lights")
    second["payload"]["display_name"] = name.upper()
    source["edits"].append(second)
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    with pytest.raises(StagingFailure) as caught:
        stage_routine(source)
    assert (caught.value.code, caught.value.object_id) == ("duplicate", "second_lights")


def test_reaction_display_name_at_limit_is_catalog_metadata():
    source = routine_change_set()
    next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")["payload"][
        "display_name"
    ] = "x" * 64
    archive = json.loads(stage_routine(source).records[3].definition_bytes)["definitions"][0]
    assert archive["display_name"] == "x" * 64
    assert "display_name" not in archive["configuration"]


def _layer5_add(edit, object_id=None):
    added = {
        **copy.deepcopy(edit),
        "object_id": object_id or edit["object_id"],
    }
    if edit["object_kind"] == "reaction" and object_id != edit["object_id"]:
        added["payload"]["display_name"] = object_id
    if object_id is not None:
        added["payload"][
            "reaction_id" if edit["object_kind"] == "reaction" else "guard_profile_id"
        ] = object_id
    return added


def _layer5_rename_reaction(active, reaction_id, display_name):
    definition = next(
        item
        for item in json.loads(active.records[3].definition_bytes)["definitions"]
        if item["reaction_id"] == reaction_id
    )
    return {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": reaction_id,
        "operation": "rename",
        "expected_fingerprint": object_definition_fingerprint("reaction", definition),
        "payload": {"display_name": display_name, "group_label": definition.get("group_label")},
    }


@pytest.mark.spec("CA4-219/S12")
@pytest.mark.parametrize(
    "payload",
    [
        {"display_name": "New"},
        {"display_name": "New", "group_label": None, "bundle": []},
    ],
)
def test_reaction_rename_requires_exact_metadata_payload(payload):
    base = stage_routine(routine_change_set())
    edit = _layer5_rename_reaction(base, "living_lights", "New")
    edit["payload"] = payload
    _layer5_error(lambda: _successor_layer5(base, [edit]), edit, "required", "/payload", {})


@pytest.mark.spec("CA4-219/S7")
def test_reaction_joins_group_by_metadata_only_rename():
    base = stage_routine(routine_change_set())
    before = json.loads(base.records[3].definition_bytes)["definitions"][0]
    edit = _layer5_rename_reaction(base, "living_lights", before["display_name"])
    edit["payload"]["group_label"] = " Evening "
    request, candidate = _successor_layer5(base, [edit])
    after = json.loads(candidate.records[3].definition_bytes)["definitions"][0]
    assert after["group_label"] == " Evening "
    assert after["configuration"] == before["configuration"]
    assert after.get("configuration_generation_id") == before.get("configuration_generation_id")
    assert candidate.impact.entries == ()
    assert decode_successor_change_set(request, base).changes[0]["fields"] == [
        {"field_path": "/group_label", "old": None, "new": " Evening "}
    ]


@pytest.mark.spec("CA4-188/S2")
def test_reaction_rename_to_composed_name_keeps_configuration():
    source = routine_change_set()
    next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")["payload"][
        "display_name"
    ] = "Explicit"
    base = stage_routine(source)
    before = json.loads(base.records[3].definition_bytes)["definitions"][0]
    _request, candidate = _successor_layer5(
        base, [_layer5_rename_reaction(base, "living_lights", None)]
    )
    after = json.loads(candidate.records[3].definition_bytes)["definitions"][0]
    assert after["display_name"] is None
    assert after["configuration"] == before["configuration"]
    assert after["plan_fingerprint"] == before["plan_fingerprint"]
    assert candidate.impact.entries == ()


@pytest.mark.spec("CA4-188/S3")
def test_reaction_revalidation_with_rename_creates_successor_configuration():
    base = stage_routine(routine_change_set())
    edit = layer5_replace_reaction(base, "living_lights")
    edit["payload"]["display_name"] = "Renamed and revalidated"
    request, candidate = _successor_layer5(base, [edit])
    before = json.loads(base.records[3].definition_bytes)["definitions"][0]
    after = json.loads(candidate.records[3].definition_bytes)["definitions"][0]
    changes = decode_successor_change_set(request, base).changes[0]["fields"]
    assert {
        "field_path": "/display_name",
        "old": before["display_name"],
        "new": "Renamed and revalidated",
    } in changes
    assert after["display_name"] == "Renamed and revalidated"
    assert after["configuration_generation_id"] != before.get("configuration_generation_id")
    assert after["execution_mode"] == "notification_only"


def test_reaction_revalidation_without_name_change_has_no_name_diff():
    source = routine_change_set()
    next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")["payload"][
        "display_name"
    ] = None
    base = stage_routine(source)
    edit = layer5_replace_reaction(base, "living_lights")
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    fields = decode_successor_change_set(request, base).changes[0]["fields"]
    assert all(field["field_path"] != "/display_name" for field in fields)


@pytest.mark.spec("CA4-191/S3")
@pytest.mark.spec("CA4-188/S5")
def test_reaction_rename_stale_fingerprint_conflicts():
    base = stage_routine(routine_change_set())
    edit = {
        **_layer5_rename_reaction(base, "living_lights", "New"),
        "expected_fingerprint": "stale",
    }
    _layer5_error(
        lambda: _successor_layer5(base, [edit]),
        edit,
        "conflict",
        "/expected_fingerprint",
        {},
    )


@pytest.mark.spec("CA4-188/S6")
def test_reaction_rename_duplicate_explicit_name_is_rejected():
    source = routine_change_set()
    first = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    first["payload"]["display_name"] = "First"
    source["edits"].append(_layer5_add(first, "second_lights"))
    source["edits"][-1]["payload"]["display_name"] = "Second"
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    edit = _layer5_rename_reaction(base, "second_lights", "FIRST")
    _layer5_error(
        lambda: _successor_layer5(base, [edit]),
        edit,
        "duplicate",
        "/display_name",
        {},
    )


@pytest.mark.spec("CA4-188/S4")
@pytest.mark.parametrize("kind", ("room", "sensor", "fusion_rule", "actuator", "person"))
def test_rename_rejects_every_non_reaction_kind_with_typed_identity(kind):
    base, _original = successor_base()
    edit = {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": "object",
        "operation": "rename",
        "expected_fingerprint": None,
        "payload": None,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    with pytest.raises(StagingFailure) as caught:
        decode_successor_change_set(request, base)
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == ("unsupported", "/operation", {}, "layer2", kind, "object")


@settings(max_examples=20, derandomize=True)
@given(
    st.sampled_from(("room", "sensor", "fusion_rule", "actuator", "person")),
    st.one_of(st.none(), st.dictionaries(st.text(max_size=8), st.integers(), max_size=4)),
)
def test_non_reaction_rename_payload_fuzz_keeps_operation_pointer(kind, payload):
    base, _original = successor_base()
    edit = {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": "object",
        "operation": "rename",
        "expected_fingerprint": None,
        "payload": payload,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    with pytest.raises(StagingFailure) as caught:
        decode_successor_change_set(request, base)
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == ("unsupported", "/operation", {}, "layer2", kind, "object")


def _breaking_reaction_preview():
    source = routine_change_set()
    base = stage_routine(source)
    actuator = base.registry.actuators.by_id["lamp"]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": "lamp",
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("actuator", actuator),
        "payload": None,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decode_successor_change_set(request, base)),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    return source, base, request, candidate


def _preview_after_layer2_removals(base, *targets):
    inventories = {
        "sensor": base.registry.sensors.by_id,
        "fusion_rule": base.registry.fusions.by_id,
        "actuator": base.registry.actuators.by_id,
    }
    edits = [
        {
            "owner_layer": "layer2",
            "object_kind": kind,
            "object_id": object_id,
            "operation": "remove",
            "expected_fingerprint": object_definition_fingerprint(
                kind, inventories[kind][object_id]
            ),
            "payload": None,
        }
        for kind, object_id in targets
    ]
    edits.sort(key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"]))
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits,
    }
    return stage_change_set_preview(
        stage_decoded_change_set(decode_successor_change_set(request, base)),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
    )


@pytest.mark.parametrize(
    ("targets", "cause"),
    [
        (("sensor", "motion"), "trigger"),
        (("actuator", "lamp"), "channel:lamp:on_off"),
    ],
)
def test_reaction_dependency_index_identifies_exact_breaking_cause(targets, cause):
    base = stage_routine(routine_change_set())
    preview = _preview_after_layer2_removals(base, targets)
    reaction_entry = next(
        entry for entry in preview.impact.entries if entry.consumer_id == "living_lights"
    )
    assert (
        reaction_entry.consumer_id,
        reaction_entry.classification,
        reaction_entry.cause,
    ) == (
        "living_lights",
        "breaking",
        cause,
    )


def test_reaction_dependency_index_orders_multiple_causes():
    base = stage_routine(routine_change_set())
    preview = _preview_after_layer2_removals(
        base,
        ("sensor", "motion"),
        ("actuator", "lamp"),
    )
    reaction_entry = next(
        entry for entry in preview.impact.entries if entry.consumer_id == "living_lights"
    )
    assert reaction_entry.classification == "breaking"
    assert json.loads(reaction_entry.cause) == [
        "channel:lamp:on_off",
        "trigger",
    ]


def test_reaction_dependency_index_skips_direct_edit_but_keeps_next_consumer():
    source = routine_change_set()
    first = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    first["payload"]["display_name"] = "First"
    source["edits"].append(_layer5_add(first, "second_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    candidate = _preview_after_layer2_removals(base, ("actuator", "lamp"))
    entries = compare_reaction_consumer_impacts(
        base.records[3],
        base.registry,
        base.semantic,
        candidate.registry,
        candidate.semantic,
        directly_edited_ids=frozenset({"living_lights"}),
        impacted_layer4_ids=frozenset(),
    )
    assert [(entry.consumer_id, entry.cause) for entry in entries] == [
        ("second_lights", "channel:lamp:on_off")
    ]


@settings(max_examples=8, derandomize=True)
@given(st.sets(st.sampled_from(("living_lights", "second_lights"))))
def test_reaction_impact_excludes_exactly_directly_edited_consumers(edited):
    source = routine_change_set()
    first = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    first["payload"]["display_name"] = "First"
    source["edits"].append(_layer5_add(first, "second_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    candidate = _preview_after_layer2_removals(base, ("actuator", "lamp"))
    entries = compare_reaction_consumer_impacts(
        base.records[3],
        base.registry,
        base.semantic,
        candidate.registry,
        candidate.semantic,
        directly_edited_ids=frozenset(edited),
        impacted_layer4_ids=frozenset(),
    )
    assert {entry.consumer_id for entry in entries} == {
        "living_lights",
        "second_lights",
    } - edited
    assert all(entry.classification == "breaking" for entry in entries)


@pytest.mark.parametrize(
    ("change", "classification"),
    [
        ({"channels": []}, "breaking"),
        ({"hold_duration": None}, "breaking"),
        (
            {
                "where": {
                    "scope": "room",
                    "room_id": "other",
                    "zone_id": None,
                    "room_ids": None,
                }
            },
            "breaking",
        ),
        ({"hold_duration": {"seconds": 900}}, "semantic_only"),
    ],
)
def test_reaction_channel_dependency_decision_table(change, classification):
    source = routine_change_set()
    base = stage_routine(
        source,
        area_names={"living": "Living", "other": "Other"} if "where" in change else None,
    )
    actuator = base.registry.actuators.by_id["lamp"]
    payload = copy.deepcopy(
        next(edit["payload"] for edit in source["edits"] if edit["object_kind"] == "actuator")
    )
    payload.update(change)
    edit = {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": "lamp",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("actuator", actuator),
        "payload": payload,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    preview = stage_change_set_preview(
        stage_decoded_change_set(decode_successor_change_set(request, base)),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    entry = next(entry for entry in preview.impact.entries if entry.layer == "layer5")
    assert (entry.classification, entry.cause) == (
        classification,
        "channel:lamp:on_off",
    )


def test_delayed_reaction_channel_impact_reads_compiled_plan_member():
    base = stage_routine(routine_change_set(maximum=3600))
    preview = _preview_after_layer2_removals(base, ("actuator", "lamp"))
    entry = next(item for item in preview.impact.entries if item.consumer_id == "living_lights")
    assert (entry.classification, entry.cause) == ("breaking", "channel:lamp:on_off")


def test_breaking_reaction_and_valid_layer5_add_share_one_impact_preview():
    source, base, request, _ = _breaking_reaction_preview()
    profile = next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile")
    request["edits"].append(_layer5_add(profile, "spare_occupancy"))
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    decoded = decode_successor_change_set(request, base)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    old_archive = json.loads(base.records[3].definition_bytes)
    archive = json.loads(candidate.records[3].definition_bytes)
    assert archive["definitions"] == old_archive["definitions"]
    assert [item["guard_profile_id"] for item in archive["guard_profiles"]] == [
        "living_occupancy",
        "spare_occupancy",
    ]
    assert [(item.consumer_id, item.classification) for item in candidate.impact.entries] == [
        ("living_lights", "breaking")
    ]
    assert candidate.impact.fingerprint != base.impact.fingerprint


def test_breaking_reaction_does_not_exempt_directly_added_reaction_from_validation():
    source, base, request, _ = _breaking_reaction_preview()
    reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    request["edits"].append(_layer5_add(reaction, "new_lights"))
    request["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    decoded = decode_successor_change_set(request, base)
    with pytest.raises(StagingFailure) as caught:
        stage_change_set_preview(
            stage_decoded_change_set(decoded),
            labels=reaction_descriptor_labels(),
            active=base,
            stored_layer5=base.records[3],
            layer5_edits=decoded.layer5_edits,
            base_composed_generation_id=request["base_composed_generation_id"],
        )
    assert (
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == (
        "layer5",
        "reaction",
        "new_lights",
    )
    assert caught.value.code == "unknown_reference"


def test_generated_casa_guard_profile_survives_a_direct_reaction_removal():
    base = stage_routine(routine_change_set())
    sensor = base.registry.sensors.by_id["motion"]
    edits = [
        {
            "owner_layer": "layer2",
            "object_kind": "sensor",
            "object_id": "motion",
            "operation": "remove",
            "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
            "payload": None,
        },
        _layer5_remove_reaction(base, "living_lights"),
    ]
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits,
    }
    decoded = decode_successor_change_set(request, base)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    archive = json.loads(candidate.records[3].definition_bytes)
    original = json.loads(base.records[3].definition_bytes)
    assert archive["definitions"] == []
    assert archive["guard_profiles"] == original["guard_profiles"]
    assert "casa_occupancy" in candidate.registry.fusions.by_id
    assert any(
        item.consumer_id == "guard_profile:living_occupancy" for item in candidate.impact.entries
    )


def test_combined_change_preserves_only_unedited_invalidated_reaction():
    source = routine_change_set()
    first = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    source["edits"].append(_layer5_add(first, "second_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    actuator = base.registry.actuators.by_id["lamp"]
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [
            {
                "owner_layer": "layer2",
                "object_kind": "actuator",
                "object_id": "lamp",
                "operation": "remove",
                "expected_fingerprint": object_definition_fingerprint("actuator", actuator),
                "payload": None,
            },
            _layer5_remove_reaction(base, "second_lights"),
        ],
    }
    decoded = decode_successor_change_set(request, base)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    archive = json.loads(candidate.records[3].definition_bytes)
    old = json.loads(base.records[3].definition_bytes)
    assert archive["definitions"] == old["definitions"][:1]
    assert [(item.consumer_id, item.classification) for item in candidate.impact.entries] == [
        ("living_lights", "breaking")
    ]


def test_catalog_name_validation_includes_archived_invalid_reactions():
    base = stage_routine(routine_change_set())
    old = json.loads(base.records[3].definition_bytes)["definitions"][0]
    old["display_name"] = "Shared"
    added = {**old, "reaction_id": "new_lights"}
    with pytest.raises(StagingFailure) as caught:
        validate_routine_catalog_names([old, added], base.registry, reaction_descriptor_labels())
    assert (caught.value.code, caught.value.object_id) == ("duplicate", "new_lights")


def test_catalog_name_validation_accepts_archived_reaction_with_removed_room():
    base = stage_routine(routine_change_set())
    archived = json.loads(base.records[3].definition_bytes)["definitions"][0]
    validate_routine_catalog_names(
        [archived],
        SimpleNamespace(rooms=SimpleNamespace(by_id={})),
        reaction_descriptor_labels(),
    )


@pytest.mark.parametrize(
    ("stored_bytes", "stored_ref", "code"),
    [
        (b'{"layer":"layer5"} ', None, "invalid_value"),
        (
            None,
            LayerGenerationRef("layer5", "layer5-" + "0" * 64, "0" * 64),
            "conflict",
        ),
    ],
)
def test_invalidated_restage_checks_stored_archive_identity(stored_bytes, stored_ref, code):
    base = stage_routine(routine_change_set())
    stored = StoredLayerDefinition(
        stored_ref or base.records[3].ref,
        stored_bytes or base.records[3].definition_bytes,
    )
    with pytest.raises(StagingFailure) as caught:
        restage_routine_reactions_with_invalidated(
            stored,
            base.registry,
            base.semantic,
            reaction_descriptor_labels(),
            (),
            frozenset(),
            frozenset(),
            frozenset(),
            frozenset({"living_lights"}),
            frozenset(),
        )
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == (code, None, {}, None, None, None)


def test_combined_change_restages_valid_reaction_and_preserves_invalid_one():
    source = routine_change_set()
    actuator = copy.deepcopy(
        next(edit for edit in source["edits"] if edit["object_kind"] == "actuator")
    )
    actuator["object_id"] = actuator["payload"]["actuator_id"] = "spare"
    actuator["payload"]["entity_id"] = "light.spare"
    reaction = copy.deepcopy(
        next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    )
    reaction["object_id"] = "spare_lights"
    reaction["payload"]["reaction_id"] = "spare_lights"
    reaction["payload"]["display_name"] = "Spare"
    reaction["payload"]["canonical_descriptor_configuration"]["bundle"][0]["actuator_id"] = "spare"
    source["edits"].extend((actuator, reaction))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    states = sample_states()
    registry = stage_first_start_change_set(
        source,
        area_names={},
        states=SimpleNamespace(
            get=lambda key: states.get("light.lamp" if key == "light.spare" else key)
        ),
    )
    base = stage_change_set_preview(
        registry,
        labels=reaction_descriptor_labels(),
        layer5_edits=decode_change_set(source).layer5_edits,
    )
    removed = base.registry.actuators.by_id["lamp"]
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [
            {
                "owner_layer": "layer2",
                "object_kind": "actuator",
                "object_id": "lamp",
                "operation": "remove",
                "expected_fingerprint": object_definition_fingerprint("actuator", removed),
                "payload": None,
            },
            _layer5_rename_reaction(base, "spare_lights", "Spare renamed"),
        ],
    }
    decoded = decode_successor_change_set(request, base)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(
                states=SimpleNamespace(
                    get=lambda key: states.get("light.lamp" if key == "light.spare" else key)
                )
            ),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    candidate = stage_change_set_preview(
        stage_change_set(decoded, snapshot),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    old = json.loads(base.records[3].definition_bytes)["definitions"]
    current = json.loads(candidate.records[3].definition_bytes)["definitions"]
    assert json.loads(candidate.records[3].definition_bytes)["layer"] == "layer5"
    assert current[0] == old[0]
    assert current[1]["display_name"] == "Spare renamed"
    assert current[1]["plan_fingerprint"] == old[1]["plan_fingerprint"]
    assert (
        candidate.records[3].ref.definition_fingerprint
        == sha256(candidate.records[3].definition_bytes).hexdigest()
    )
    assert candidate.records[3].ref.generation_id == (
        "layer5-" + candidate.records[3].ref.definition_fingerprint
    )
    restaged = restage_routine_reactions_with_invalidated(
        base.records[3],
        candidate.registry,
        candidate.semantic,
        reaction_descriptor_labels(),
        decoded.layer5_edits,
        frozenset(),
        frozenset(),
        frozenset({"spare_lights"}),
        frozenset({"living_lights"}),
        frozenset(),
    )
    assert restaged.reaction_ids == ("living_lights", "spare_lights")
    assert restaged.record.definition_bytes == candidate.records[3].definition_bytes
    assert [(item.consumer_id, item.classification) for item in candidate.impact.entries] == [
        ("living_lights", "breaking")
    ]


def test_reaction_channel_removal_is_breaking_and_requires_exact_confirmation():
    _source, successor_base, request, candidate = _breaking_reaction_preview()
    assert [
        (entry.layer, entry.consumer_id, entry.classification) for entry in candidate.impact.entries
    ] == [("layer5", "living_lights", "breaking")]
    assert candidate.impact.requires_confirmation
    with pytest.raises(ValueError, match="requires administrator confirmation"):
        validate_composed_impact_confirmation(
            request["base_composed_generation_id"], candidate.impact, None
        )
    with pytest.raises(ValueError, match="fingerprint differs"):
        validate_composed_impact_confirmation(
            request["base_composed_generation_id"], candidate.impact, "stale"
        )
    validate_composed_impact_confirmation(
        request["base_composed_generation_id"],
        candidate.impact,
        candidate.impact.fingerprint,
    )


@pytest.mark.asyncio
async def test_breaking_reaction_commit_disables_authority_and_decision(tmp_path):
    source, base, request, candidate = _breaking_reaction_preview()
    runtime = await start_ha_runtime(tmp_path / "breaking-reaction.sqlite3")
    try:
        first = await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=base.impact.fingerprint,
        )
        request = {
            **request,
            "base_composed_generation_id": first.composed_generation_id,
        }
        active = runtime.active_composition
        candidate = stage_change_set_preview(
            stage_decoded_change_set(decode_successor_change_set(request, active)),
            labels=reaction_descriptor_labels(),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
        )
        with sqlite3.connect(tmp_path / "breaking-reaction.sqlite3") as connection:
            generation_id = connection.execute(
                "SELECT configuration_generation_id FROM reaction_configurations_v1"
            ).fetchone()[0]
        await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                "promote-before-break",
                "correlation",
                "admin",
                "living_lights",
                generation_id,
                None,
            ),
            is_admin=True,
        )
        owner = HAActiveCycle(
            SimpleNamespace(
                states=sample_states(), loop=asyncio.get_running_loop(), is_running=True
            ),
            runtime,
            active,
            control=NoBusControlIngress(),
        )
        cancellations = []
        original_cancel = owner._routine_delay.cancel_reactions

        def observe_cancel(ids):
            cancellations.append(ids)
            original_cancel(ids)

        owner._routine_delay.cancel_reactions = observe_cancel
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="remove-channel",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        committed = runtime.active_composition
        assert committed.producers.manifest.invalidated_dependents == ("layer5:living_lights",)
        assert len(json.loads(committed.records[3].definition_bytes)["definitions"]) == 1
        owner._swap_composition(
            committed,
            plan_layer2_cutover(
                active.registry,
                committed.registry,
                previous_state_claims=active.producers.composition.state_claims,
                candidate_state_claims=committed.producers.composition.state_claims,
            ),
            None,
        )
        assert cancellations == [frozenset({"living_lights"})]
        assert (
            sum(
                item.key.fact_type.startswith("reaction.decision.")
                for item in owner._pending_terminals
            )
            == 1
        )
        assert owner._routine_plans == ()
        await owner.aclose()
        with sqlite3.connect(tmp_path / "breaking-reaction.sqlite3") as connection:
            assert connection.execute(
                "SELECT administrative_action_authorized, household_consent "
                "FROM reaction_authority_transitions_v1 ORDER BY sequence DESC LIMIT 1"
            ).fetchone() == (0, 0)
        feed = ReactionAutomationFeed()
        feed.activate(committed)
        assert list(feed.states.values()) == ["invalid"]
        assert (await runtime.frozen_reaction_authority()).active_modes[0][
            2
        ] == "configuration_invalid"
    finally:
        await runtime.aclose()


@given(st.sets(st.sampled_from(["living_lights", "spare_lights"])))
def test_invalid_reactions_exclude_exactly_their_decision_claims(invalidated):
    base = stage_routine(routine_change_set())
    archive = json.loads(base.records[3].definition_bytes)
    later = copy.deepcopy(archive["definitions"][0])
    later["reaction_id"] = "spare_lights"
    archive["definitions"].append(later)
    layer5 = stage_layer_record(base.records[3].ref, archive)
    claims = reaction_decision_claims(layer5, frozenset(invalidated))
    assert {claim.fact_type for claim in claims} == {
        "reaction.decision." + sha256(canonical_json_bytes([reaction_id])).hexdigest()
        for reaction_id in ("living_lights", "spare_lights")
        if reaction_id not in invalidated
    }


@pytest.mark.asyncio
async def test_invalid_reaction_survives_unrelated_commit_restart_and_revalidation(
    tmp_path,
):
    source, base, _, _ = _breaking_reaction_preview()
    path = tmp_path / "invalid-reaction-lifecycle.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=base.impact.fingerprint,
        )

        async def commit(edits, operation_id):
            active = runtime.active_composition
            request = {
                "base_composed_generation_id": active.producers.manifest.composed_generation_id,
                "edits": edits,
            }
            decoded = decode_successor_change_set(request, active)
            preview = stage_change_set_preview(
                stage_decoded_change_set(decoded),
                labels=reaction_descriptor_labels(),
                active=active,
                stored_layer5=active.records[3],
                layer5_edits=decoded.layer5_edits,
                base_composed_generation_id=request["base_composed_generation_id"],
            )
            await runtime.commit_successor(
                preview,
                base_composed_generation_id=request["base_composed_generation_id"],
                actor_ref="admin",
                operation_id=operation_id,
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=preview.impact.fingerprint,
            )
            return preview

        await commit(
            [
                successor_edit(
                    "actuator",
                    "lamp",
                    runtime.active_composition.registry.actuators.by_id["lamp"],
                    "remove",
                    None,
                )
            ],
            "break",
        )
        invalid = runtime.active_composition
        room = invalid.registry.rooms.by_id["living"]
        room_payload = asdict(room)
        await commit(
            [
                successor_edit(
                    "room",
                    "living",
                    room,
                    "replace",
                    {**room_payload, "display_name": "Lounge"},
                )
            ],
            "unrelated",
        )
        assert runtime.active_composition.producers.manifest.invalidated_dependents == ()
        assert runtime.active_composition.current_invalidated == frozenset({"layer5:living_lights"})
    finally:
        await runtime.aclose()

    runtime = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(SimpleNamespace(states=sample_states()), runtime)
        active = runtime.active_composition
        assert active.producers.manifest.invalidated_dependents == ()
        assert active.current_invalidated == frozenset({"layer5:living_lights"})
        assert len(json.loads(active.records[3].definition_bytes)["definitions"]) == 1
        assert (await runtime.frozen_reaction_authority()).active_modes[0][
            2
        ] == "configuration_invalid"

        lamp_payload = next(
            edit["payload"] for edit in source["edits"] if edit["object_kind"] == "actuator"
        )
        restore = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [_add("actuator", "lamp", lamp_payload)],
        }
        decoded = decode_successor_change_set(restore, active)
        preview = stage_change_set_preview(
            stage_decoded_change_set(decoded),
            labels=reaction_descriptor_labels(),
            active=active,
            stored_layer5=active.records[3],
            layer5_edits=decoded.layer5_edits,
            base_composed_generation_id=restore["base_composed_generation_id"],
        )
        await runtime.commit_successor(
            preview,
            base_composed_generation_id=restore["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="restore-lamp",
            change_set_fingerprint=fingerprint_change_set(restore),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        active = runtime.active_composition
        request, preview = _successor_layer5(
            active,
            [layer5_replace_reaction(active, "living_lights")],
            await runtime.retained_reaction_roots(),
        )
        assert preview.producers.manifest.invalidated_dependents == ()
        await runtime.commit_successor(
            preview,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="revalidate",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition.producers.manifest.invalidated_dependents == ()
        assert len(runtime.active_composition.producers.composition.state_claims) > len(
            active.producers.composition.state_claims
        )
    finally:
        await runtime.aclose()


def test_reaction_upstream_execution_change_is_semantic_only():
    source = routine_change_set()
    base = stage_routine(source)
    sensor = base.registry.sensors.by_id["motion"]
    payload = copy.deepcopy(
        next(edit["payload"] for edit in source["edits"] if edit["object_id"] == "motion")
    )
    payload["correlation_group"] = "new-pir-group"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "motion",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decode_successor_change_set(request, base)),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    assert {
        (entry.layer, entry.consumer_id, entry.classification) for entry in candidate.impact.entries
    } == {
        ("layer4", "room_occupancy:living", "semantic_only"),
        ("layer4", "casa_occupancy:casa", "semantic_only"),
        ("layer5", "guard_profile:living_occupancy", "semantic_only"),
        ("layer5", "living_lights", "semantic_only"),
    }
    assert candidate.records[3].definition_bytes == base.records[3].definition_bytes


@pytest.mark.asyncio
async def test_semantic_only_commit_retains_reaction_generation_and_authority(tmp_path):
    source = routine_change_set()
    base = stage_routine(source)
    path = tmp_path / "semantic-reaction.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=base.impact.fingerprint,
        )
        active = runtime.active_composition
        with sqlite3.connect(path) as connection:
            generation_id = connection.execute(
                "SELECT configuration_generation_id FROM reaction_configurations_v1"
            ).fetchone()[0]
        await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                "promote-semantic",
                "correlation",
                "admin",
                "living_lights",
                generation_id,
                None,
            ),
            is_admin=True,
        )
        before = await runtime.frozen_reaction_authority()
        sensor = active.registry.sensors.by_id["motion"]
        payload = copy.deepcopy(
            next(edit["payload"] for edit in source["edits"] if edit["object_id"] == "motion")
        )
        payload["correlation_group"] = "new-pir-group"
        request = {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [successor_edit("sensor", "motion", sensor, "replace", payload)],
        }
        decoded = decode_successor_change_set(request, active)
        preview = stage_change_set_preview(
            stage_decoded_change_set(decoded),
            labels=reaction_descriptor_labels(),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=request["base_composed_generation_id"],
        )
        assert any(
            entry.classification == "semantic_only" and entry.consumer_id == "living_lights"
            for entry in preview.impact.entries
        )
        await runtime.commit_successor(
            preview,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="semantic",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition.producers.manifest.invalidated_dependents == ()
        assert (
            runtime.active_composition.records[3].definition_bytes
            == active.records[3].definition_bytes
        )
        after = await runtime.frozen_reaction_authority()
        assert after.active_modes == before.active_modes
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_authority_transitions_v1"
            ).fetchone() == (1,)
    finally:
        await runtime.aclose()


def test_casa_upstream_change_impacts_guard_profile_and_reaction_semantically():
    source = routine_change_set()
    base = stage_routine(source)
    sensor = base.registry.sensors.by_id["casa_motion"]
    payload = copy.deepcopy(
        next(edit["payload"] for edit in source["edits"] if edit["object_id"] == "casa_motion")
    )
    payload["correlation_group"] = "casa-pir-new"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "casa_motion",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    preview = stage_change_set_preview(
        stage_decoded_change_set(decode_successor_change_set(request, base)),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
    )
    assert {
        (entry.layer, entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    } == {
        (
            "layer5",
            "guard_profile:living_occupancy",
            "semantic_only",
            "occupancy guard",
        ),
        ("layer5", "living_lights", "semantic_only", "guard"),
    }


@pytest.mark.asyncio
async def test_nonempty_impact_record_survives_commit_and_restart(tmp_path):
    base, original, edit = _s1b_case("sensor", "replace")
    path = tmp_path / "impact-restart.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first = await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(original),
            reviewed_fingerprint=base.impact.fingerprint,
        )
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [edit],
        }
        active = runtime.active_composition
        preview = stage_change_set_preview(
            stage_decoded_change_set(decode_successor_change_set(request, active)),
            labels=reaction_descriptor_labels(),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=first.composed_generation_id,
        )
        assert preview.impact.entries
        committed = await runtime.commit_successor(
            preview,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="semantic-successor",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert committed.impact_fingerprint == preview.impact.fingerprint
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.stored_composition.impact == preview.impact
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        assert restarted.active_composition.impact == preview.impact
    finally:
        await restarted.aclose()


def _layer5_remove_reaction(active, reaction_id):
    definition = next(
        item
        for item in json.loads(active.records[3].definition_bytes)["definitions"]
        if item["reaction_id"] == reaction_id
    )
    return {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": reaction_id,
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("reaction", definition),
        "payload": None,
    }


@pytest.mark.asyncio
async def test_reaction_remove_keeps_root_and_disables_authority(tmp_path):
    source = routine_change_set()
    first = stage_routine(source)
    path = tmp_path / "reaction-remove.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        active = runtime.active_composition
        with sqlite3.connect(path) as connection:
            generation_id = connection.execute(
                "SELECT configuration_generation_id FROM reaction_configurations_v1"
            ).fetchone()[0]
        await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                "promote-before-remove",
                "correlation",
                "admin",
                "living_lights",
                generation_id,
                None,
            ),
            is_admin=True,
        )
        request, candidate = _successor_layer5(
            active, [_layer5_remove_reaction(active, "living_lights")]
        )
        assert candidate.removed_reaction_ids == frozenset({"living_lights"})
        assert candidate.replaced_reaction_ids == frozenset()
        assert json.loads(candidate.records[3].definition_bytes)["definitions"] == []
        owner = HAActiveCycle(
            SimpleNamespace(
                states=sample_states(), loop=asyncio.get_running_loop(), is_running=True
            ),
            runtime,
            active,
            control=NoBusControlIngress(),
        )
        cancellation_calls = []
        original_cancel = owner._routine_delay.cancel_reactions

        def observe_cancel(ids):
            cancellation_calls.append(ids)
            original_cancel(ids)

        owner._routine_delay.cancel_reactions = observe_cancel
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="remove",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        owner._swap_composition(
            runtime.active_composition,
            plan_layer2_cutover(
                active.registry,
                candidate.registry,
                previous_state_claims=active.producers.composition.state_claims,
                candidate_state_claims=candidate.producers.composition.state_claims,
            ),
            None,
        )
        assert cancellation_calls == [frozenset({"living_lights"})]
        assert len(owner._pending_terminals) == 1
        assert owner._pending_terminals[0].key.fact_type.startswith("reaction.decision.")
        await owner.aclose()
        with sqlite3.connect(path) as connection:
            assert connection.execute("SELECT COUNT(*) FROM reaction_roots_v1").fetchone() == (1,)
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT administrative_action_authorized, household_consent "
                "FROM reaction_authority_transitions_v1 ORDER BY sequence DESC LIMIT 1"
            ).fetchone() == (0, 0)
        assert (await runtime.frozen_reaction_authority()).active_modes == ()
        feed = ReactionAutomationFeed()
        feed.activate(active)
        feed.activate(runtime.active_composition)
        assert feed.definitions == {}
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        assert (
            json.loads(restarted.active_composition.records[3].definition_bytes)["definitions"]
            == []
        )
        assert (await restarted.frozen_reaction_authority()).active_modes == ()
    finally:
        await restarted.aclose()


def _in_memory_roots(active):
    """Opaque prior generation ids for compositions with no durable store."""
    archive = json.loads(active.records[3].definition_bytes)
    return RetainedReactionRoots(
        {item["reaction_id"]: "prior-" + item["reaction_id"] for item in archive["definitions"]},
        frozenset(),
    )


def _successor_layer5(active, edits, retained_roots=None):
    if retained_roots is None:
        retained_roots = _in_memory_roots(active)
    request = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": sorted(
            edits,
            key=lambda edit: (
                edit["owner_layer"],
                edit["object_kind"],
                edit["object_id"],
            ),
        ),
    }
    decoded = decode_successor_change_set(request, active)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        stored_layer5=active.records[3],
        active=active,
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
        retained_roots=retained_roots,
    )
    return request, candidate


def _layer5_error(call, edit, code, path, params):
    with pytest.raises(StagingFailure) as caught:
        call()
    if edit["object_kind"] == "reaction" and path is not None:
        head = path.split("/")[1]
        if head in {
            "trigger",
            "canonical_envelope",
            "bundle",
            "guard_profile_id",
            "timing_path_id",
            "maximum_delay_seconds",
            "minimum_delay_seconds",
            "seed_delay_seconds",
        }:
            path = "/canonical_descriptor_configuration" + path
    assert (
        caught.value.code,
        caught.value.field_path,
        caught.value.params,
        caught.value.owner_layer,
        caught.value.object_kind,
        caught.value.object_id,
    ) == (code, path, params, "layer5", edit["object_kind"], edit["object_id"])


@pytest.mark.spec("CA4-193/S12")
def test_reaction_editable_definition_round_trips_replace_and_diff():
    base = stage_routine(routine_change_set())
    archived = json.loads(base.records[3].definition_bytes)["definitions"][0]
    definition = encode_layer5_definition("reaction", archived)
    edit = layer5_replace_reaction(base, "living_lights", definition)
    request, candidate = _successor_layer5(base, [edit])
    assert decode_successor_change_set(request, base).changes[0]["fields"] == []
    next_archived = json.loads(candidate.records[3].definition_bytes)["definitions"][0]
    assert encode_layer5_definition("reaction", next_archived) == definition
    assert edit["expected_fingerprint"] == sha256(canonical_json_bytes(definition)).hexdigest()
    changed = copy.deepcopy(definition)
    changed["canonical_descriptor_configuration"]["bundle"][0]["parameters"]["power"] = True
    changed_edit = layer5_replace_reaction(base, "living_lights", changed)
    changed_request = {
        "base_composed_generation_id": request["base_composed_generation_id"],
        "edits": [changed_edit],
    }
    assert {
        "field_path": "/canonical_descriptor_configuration/bundle/0/parameters/power",
        "old": False,
        "new": True,
    } in decode_successor_change_set(changed_request, base).changes[0]["fields"]


async def _commit_layer5(runtime, edits, operation_id):
    request, candidate = _successor_layer5(
        runtime.active_composition, edits, await runtime.retained_reaction_roots()
    )
    await runtime.commit_successor(
        candidate,
        base_composed_generation_id=request["base_composed_generation_id"],
        actor_ref="admin",
        operation_id=operation_id,
        change_set_fingerprint=fingerprint_change_set(request),
        reviewed_fingerprint=candidate.impact.fingerprint,
    )
    return candidate


@pytest.mark.parametrize(
    ("promote", "remove_guard"), [(False, False), (True, False), (False, True)]
)
@pytest.mark.asyncio
async def test_removed_reaction_readd_appends_generation_without_authority(
    tmp_path, promote, remove_guard
):
    """Two remove/re-add cycles of an unchanged Reaction (I6g-r2, D-I6-6)."""
    from custom_components.heima.v3.storage.sqlite_reaction_governance import (
        read_reaction_authority,
    )

    source = routine_change_set()
    first = stage_routine(source)
    path = tmp_path / "reaction-readd.sqlite3"
    runtime = await start_ha_runtime(path)

    def generations():
        with sqlite3.connect(path) as connection:
            return connection.execute(
                "SELECT generation_index, configuration_generation_id "
                "FROM reaction_configurations_v1 ORDER BY generation_index"
            ).fetchall()

    async def promote_head(cycle):
        result = await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                f"promote-{cycle}",
                "correlation",
                "admin",
                "living_lights",
                generations()[-1][1],
                None,
            ),
            is_admin=True,
        )
        assert result.outcome == "applied"

    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        for cycle in (1, 2):
            if promote:
                await promote_head(cycle)
            removals = [_layer5_remove_reaction(runtime.active_composition, "living_lights")]
            if remove_guard:
                profile = json.loads(runtime.active_composition.records[3].definition_bytes)[
                    "guard_profiles"
                ][0]
                removals.append(
                    {
                        "owner_layer": "layer5",
                        "object_kind": "guard_profile",
                        "object_id": profile["guard_profile_id"],
                        "operation": "remove",
                        "expected_fingerprint": object_definition_fingerprint(
                            "guard_profile", profile
                        ),
                        "payload": None,
                    }
                )
            await _commit_layer5(runtime, removals, f"remove-reaction-{cycle}")
            stored_before_add = runtime.active_composition.records[3]
            additions = [
                _layer5_add(next(e for e in source["edits"] if e["object_kind"] == "reaction"))
            ]
            if remove_guard:
                additions.append(
                    _layer5_add(
                        next(e for e in source["edits"] if e["object_kind"] == "guard_profile")
                    )
                )
            candidate = await _commit_layer5(runtime, additions, f"readd-reaction-{cycle}")
            if remove_guard:
                assert restage_routine_reactions(
                    stored_before_add,
                    candidate.registry,
                    candidate.semantic,
                    reaction_descriptor_labels(),
                    tuple(additions),
                    frozenset(),
                    frozenset(),
                    frozenset(),
                    frozenset({"living_lights"}),
                    {"living_lights": "prior-living_lights"},
                ).reaction_ids == ("living_lights",)
            definition = json.loads(candidate.records[3].definition_bytes)["definitions"][0]
            assert definition["execution_mode"] == "notification_only"
            rows = generations()
            assert [row[0] for row in rows] == list(range(cycle + 1))
            assert len({row[1] for row in rows}) == cycle + 1
            assert rows[-1][1].startswith("reaction-config-")
            assert definition["configuration_generation_id"] == rows[-1][1]
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT COUNT(*) FROM reaction_roots_v1").fetchone() == (
                    1,
                )
                authority = read_reaction_authority(connection, "living_lights")
                assert authority.administrative_action_authorized is False
                assert authority.household_consent is False
                assert authority.consent_granted_by is None
                if remove_guard:
                    assert connection.execute(
                        "SELECT generation_index FROM reaction_guard_profiles_v1 "
                        "ORDER BY generation_index"
                    ).fetchall() == [(index,) for index in range(cycle + 1)]
            assert (await runtime.frozen_reaction_authority()).active_modes == (
                ("living_lights", rows[-1][1], "notification_only"),
            )
        stored_archive = runtime.active_composition.records[3]
    finally:
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        assert restarted.active_composition.records[3] == stored_archive
        assert len(generations()) == 3
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_removed_guard_profile_readd_appends_generation(tmp_path):
    source = routine_change_set()
    source["edits"] = [e for e in source["edits"] if e["object_kind"] != "reaction"]
    first = stage_routine(source)
    path = tmp_path / "profile-readd.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        profile = json.loads(runtime.active_composition.records[3].definition_bytes)[
            "guard_profiles"
        ][0]
        edit = {
            "owner_layer": "layer5",
            "object_kind": "guard_profile",
            "object_id": profile["guard_profile_id"],
            "operation": "remove",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", profile),
            "payload": None,
        }
        await _commit_layer5(runtime, [edit], "remove-profile")
        addition = _layer5_add(
            next(e for e in source["edits"] if e["object_kind"] == "guard_profile")
        )
        await _commit_layer5(runtime, [addition], "readd-profile")
        with sqlite3.connect(path) as connection:
            rows = connection.execute(
                "SELECT generation_index, guard_profile_generation_id FROM reaction_guard_profiles_v1 "
                "WHERE guard_profile_id=? ORDER BY generation_index",
                (profile["guard_profile_id"],),
            ).fetchall()
        assert [row[0] for row in rows] == [0, 1]
        assert rows[0][1] != rows[1][1]
        assert rows[1][1].startswith("guard-profile-")
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_guard_profile_replace_appends_new_fingerprint_generation(tmp_path):
    source = routine_change_set()
    guard_edit = next(e for e in source["edits"] if e["object_kind"] == "guard_profile")
    source["edits"].append(_layer5_add(guard_edit, "spare_guard"))
    source["edits"].append(_layer5_add(guard_edit, "spare_guard_2"))
    source["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    first = stage_routine(source, area_names={"living": "Living", "other": "Other"})
    path = tmp_path / "profile-replace.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        profile = next(
            p
            for p in json.loads(runtime.active_composition.records[3].definition_bytes)[
                "guard_profiles"
            ]
            if p["guard_profile_id"] == "spare_guard"
        )
        changed = encode_layer5_definition("guard_profile", profile)
        changed["subject"] = {
            "scope": "room",
            "room_id": "other",
            "zone_id": None,
            "room_ids": None,
        }
        edit = {
            "owner_layer": "layer5",
            "object_kind": "guard_profile",
            "object_id": "spare_guard",
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", profile),
            "payload": changed,
        }
        second = next(
            p
            for p in json.loads(runtime.active_composition.records[3].definition_bytes)[
                "guard_profiles"
            ]
            if p["guard_profile_id"] == "spare_guard_2"
        )
        second_edit = {
            **edit,
            "object_id": "spare_guard_2",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", second),
            "payload": {**changed, "guard_profile_id": "spare_guard_2"},
        }
        candidate = await _commit_layer5(runtime, [edit, second_edit], "replace-profile")
        assert candidate.replaced_guard_profile_ids == frozenset({"spare_guard", "spare_guard_2"})
        with sqlite3.connect(path) as connection:
            rows = connection.execute(
                "SELECT generation_index, definition_fingerprint FROM reaction_guard_profiles_v1 "
                "WHERE guard_profile_id='spare_guard' ORDER BY generation_index"
            ).fetchall()
        archived_profile = next(
            item
            for item in json.loads(candidate.records[3].definition_bytes)["guard_profiles"]
            if item["guard_profile_id"] == "spare_guard"
        )
        assert rows == [
            (0, sha256(canonical_json_bytes(profile["definition"])).hexdigest()),
            (
                1,
                sha256(canonical_json_bytes(archived_profile["definition"])).hexdigest(),
            ),
        ]
        with sqlite3.connect(path) as connection:
            successors = connection.execute(
                "SELECT guard_profile_generation_id FROM reaction_guard_profiles_v1 "
                "WHERE guard_profile_id IN ('spare_guard', 'spare_guard_2') "
                "AND generation_index=1"
            ).fetchall()
        assert len({row[0] for row in successors}) == 2
        assert all(row[0].startswith("guard-profile-") for row in successors)
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-180/S2")
@pytest.mark.spec("CA4-207/S1")
def test_removed_guard_profile_binds_error_but_replacement_previews_breaking():
    source = routine_change_set()
    source["edits"].sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
    base = stage_routine(source, area_names={"living": "Living", "other": "Other"})
    profile = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    edit = {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": profile["guard_profile_id"],
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("guard_profile", profile),
        "payload": None,
    }
    _layer5_error(
        lambda: _successor_layer5(base, [edit]),
        edit,
        "unknown_reference",
        None,
        {"reference_kind": "guard_profile"},
    )
    moved = encode_layer5_definition("guard_profile", profile)
    moved["subject"]["room_id"] = "other"
    replacement = {**edit, "operation": "replace", "payload": moved}
    _request, candidate = _successor_layer5(base, [replacement])
    assert ("living_lights", "breaking", "guard profile") in {
        (entry.consumer_id, entry.classification, entry.cause) for entry in candidate.impact.entries
    }


@pytest.mark.parametrize(
    ("field", "value", "code", "path"),
    [
        ("payload", {}, "invalid_value", "/payload"),
        ("expected_fingerprint", "stale", "conflict", "/expected_fingerprint"),
        ("object_id", "missing", "unknown_reference", "/object_id"),
    ],
)
def test_reaction_remove_rejects_invalid_edit(field, value, code, path):
    active = stage_routine(routine_change_set())
    edit = _layer5_remove_reaction(active, "living_lights")
    edit[field] = value
    request = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    _layer5_error(lambda: decode_successor_change_set(request, active), edit, code, path, {})


def test_reaction_remove_preserves_untouched_catalog_entry():
    source = routine_change_set()
    reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    source["edits"].append(_layer5_add(reaction, "other_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    active = stage_routine(source)
    before = {
        item["reaction_id"]: item
        for item in json.loads(active.records[3].definition_bytes)["definitions"]
    }
    _, candidate = _successor_layer5(active, [_layer5_remove_reaction(active, "living_lights")])
    assert json.loads(candidate.records[3].definition_bytes)["definitions"] == [
        before["other_lights"]
    ]


@pytest.mark.asyncio
async def test_two_reaction_removals_keep_distinct_authority_history(tmp_path):
    source = routine_change_set()
    reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    source["edits"].append(_layer5_add(reaction, "other_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    path = tmp_path / "two-removals.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first = stage_routine(source)
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        active = runtime.active_composition
        request, candidate = _successor_layer5(
            active,
            [
                _layer5_remove_reaction(active, reaction_id)
                for reaction_id in ("living_lights", "other_lights")
            ],
        )
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="remove-both",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        with sqlite3.connect(path) as connection:
            assert connection.execute("SELECT COUNT(*) FROM reaction_roots_v1").fetchone() == (2,)
            rows = connection.execute(
                "SELECT reaction_id, authority_transition_id FROM reaction_authority_transitions_v1"
            ).fetchall()
            assert len(rows) == 2
            assert {row[0] for row in rows} == {"living_lights", "other_lights"}
            assert len({row[1] for row in rows}) == 2
    finally:
        await runtime.aclose()


@given(
    payload=st.one_of(
        st.integers(),
        st.text(),
        st.lists(st.integers()),
        st.dictionaries(st.text(), st.integers()),
    )
)
@settings(max_examples=20)
def test_reaction_remove_payload_pointer_fuzz(payload):
    active = stage_routine(routine_change_set())
    edit = _layer5_remove_reaction(active, "living_lights")
    edit["payload"] = payload
    request = {
        "base_composed_generation_id": active.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    _layer5_error(
        lambda: decode_successor_change_set(request, active),
        edit,
        "invalid_value",
        "/payload",
        {},
    )


@pytest.mark.spec("CA4-180/S2")
@pytest.mark.asyncio
async def test_successor_layer5_adds_guard_then_reaction_and_publishes_catalog(
    tmp_path,
):
    source = routine_change_set()
    initial = {
        **source,
        "edits": [edit for edit in source["edits"] if edit["owner_layer"] == "layer2"],
    }
    first = stage_change_set_preview(
        stage_first_start_change_set(initial, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    )
    runtime = await start_ha_runtime(tmp_path / "layer5-add.sqlite3")
    feed = ReactionAutomationFeed()
    runtime.listen_active_composition(feed.activate)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(initial),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        for number, kind in enumerate(("guard_profile", "reaction"), 1):
            edit = _layer5_add(next(e for e in source["edits"] if e["object_kind"] == kind))
            request, candidate = _successor_layer5(runtime.active_composition, [edit])
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=request["base_composed_generation_id"],
                actor_ref="admin",
                operation_id=f"layer5-{number}",
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        assert "heima_v3_automation_living_lights" in feed.definitions
        archive = json.loads(runtime.active_composition.records[3].definition_bytes)
        assert archive["definitions"][0]["execution_mode"] == "notification_only"
        with sqlite3.connect(tmp_path / "layer5-add.sqlite3") as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_guard_profiles_v1"
            ).fetchone() == (1,)
            assert connection.execute("SELECT COUNT(*) FROM reaction_roots_v1").fetchone() == (1,)
            assert connection.execute(
                "SELECT generation_index FROM reaction_configurations_v1"
            ).fetchone() == (0,)
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-180/S2")
@pytest.mark.asyncio
async def test_successor_reaction_reuses_saved_guard_and_preserves_existing_generation(
    tmp_path,
):
    source = routine_change_set()
    first = stage_routine(source)
    runtime = await start_ha_runtime(tmp_path / "layer5-existing.sqlite3")
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        old_archive = json.loads(runtime.active_composition.records[3].definition_bytes)
        with sqlite3.connect(tmp_path / "layer5-existing.sqlite3") as connection:
            old_generation = connection.execute(
                "SELECT configuration_generation_id FROM reaction_configurations_v1 "
                "WHERE reaction_id='living_lights'"
            ).fetchone()[0]
        promotion = await runtime.command_reaction_authority(
            ReactionAuthorityRequest(
                "promote",
                "promote-old",
                "correlation",
                "admin",
                "living_lights",
                old_generation,
                None,
            ),
            is_admin=True,
        )
        assert promotion.outcome == "applied"
        new_profile = _layer5_add(
            next(e for e in source["edits"] if e["object_kind"] == "guard_profile"),
            "z_extra_profile",
        )
        profile_request, profile_candidate = _successor_layer5(
            runtime.active_composition, [new_profile]
        )
        await runtime.commit_successor(
            profile_candidate,
            base_composed_generation_id=profile_request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="extra-profile",
            change_set_fingerprint=fingerprint_change_set(profile_request),
            reviewed_fingerprint=profile_candidate.impact.fingerprint,
        )
        new_edit = _layer5_add(
            next(e for e in source["edits"] if e["object_kind"] == "reaction"),
            "new_lights",
        )
        request, candidate = _successor_layer5(runtime.active_composition, [new_edit])
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="new-reaction",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        new_archive = json.loads(runtime.active_composition.records[3].definition_bytes)
        assert new_archive["definitions"][0] == old_archive["definitions"][0]
        assert new_archive["definitions"][1]["execution_mode"] == "notification_only"
        with sqlite3.connect(tmp_path / "layer5-existing.sqlite3") as connection:
            rows = connection.execute(
                "SELECT reaction_id, configuration_generation_id FROM reaction_configurations_v1 "
                "ORDER BY reaction_id"
            ).fetchall()
            assert {row[0] for row in rows} == {"living_lights", "new_lights"}
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1 WHERE reaction_id='living_lights'"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_guard_profiles_v1"
            ).fetchone() == (2,)
            assert next(row[1] for row in rows if row[0] == "living_lights") == old_generation
            assert connection.execute(
                "SELECT authority_transition_id FROM reaction_authority_transitions_v1 "
                "WHERE reaction_id='living_lights'"
            ).fetchone() == (promotion.resulting_ref,)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_alternating_reaction_replace_appends_distinct_generations(tmp_path):
    """Replace X->Y->X->Y keeps indices contiguous and ids distinct (I6g-r2, D-I6-6)."""
    source = routine_change_set()
    first = stage_routine(source)
    path = tmp_path / "reaction-alternate.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        original = json.loads(runtime.active_composition.records[3].definition_bytes)[
            "definitions"
        ][0]["configuration"]
        power = original["bundle"][0]["parameters"]["power"]
        configurations = []
        for step, value in enumerate((not power, power, not power, power), start=1):
            edit = layer5_replace_reaction(runtime.active_composition, "living_lights")
            edit["payload"]["canonical_descriptor_configuration"]["bundle"][0]["parameters"][
                "power"
            ] = value
            await _commit_layer5(runtime, [edit], f"alternate-{step}")
            configurations.append(
                json.loads(runtime.active_composition.records[3].definition_bytes)["definitions"][0]
            )
        with sqlite3.connect(path) as connection:
            rows = connection.execute(
                "SELECT generation_index, configuration_generation_id "
                "FROM reaction_configurations_v1 ORDER BY generation_index"
            ).fetchall()
        assert [row[0] for row in rows] == [0, 1, 2, 3, 4]
        assert len({row[1] for row in rows}) == 5
        assert all(row[1].startswith("reaction-config-") for row in rows[1:])
        assert [item["configuration_generation_id"] for item in configurations] == [
            row[1] for row in rows[1:]
        ]
        assert configurations[0]["plan_fingerprint"] == configurations[2]["plan_fingerprint"]
        stored_archive = runtime.active_composition.records[3]
    finally:
        await runtime.aclose()

    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        assert restarted.active_composition.records[3] == stored_archive
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_identical_revalidation_appends_generations_and_preserves_untouched_authority(
    tmp_path,
):
    source = routine_change_set()
    first = stage_routine(source)
    path = tmp_path / "reaction-replace.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        second = _layer5_add(
            next(edit for edit in source["edits"] if edit["object_kind"] == "reaction"),
            "new_lights",
        )
        request, candidate = _successor_layer5(runtime.active_composition, [second])
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="add-second",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        with sqlite3.connect(path) as connection:
            old_ids = dict(
                connection.execute(
                    "SELECT reaction_id, configuration_generation_id FROM reaction_configurations_v1"
                )
            )
        for reaction_id in ("living_lights", "new_lights"):
            promotion = await runtime.command_reaction_authority(
                ReactionAuthorityRequest(
                    "promote",
                    "promote-" + reaction_id,
                    "correlation",
                    "admin",
                    reaction_id,
                    old_ids[reaction_id],
                    None,
                ),
                is_admin=True,
            )
            assert promotion.outcome == "applied"
        untouched = json.loads(runtime.active_composition.records[3].definition_bytes)[
            "definitions"
        ][1]
        ids = [old_ids["living_lights"]]
        for index in (1, 2, 3):
            edit = layer5_replace_reaction(runtime.active_composition, "living_lights")
            prior_plan = json.loads(runtime.active_composition.records[3].definition_bytes)[
                "definitions"
            ][0]["plan_fingerprint"]
            if index == 3:
                edit["payload"]["canonical_descriptor_configuration"]["bundle"][0]["parameters"][
                    "power"
                ] = True
            request, candidate = _successor_layer5(
                runtime.active_composition,
                [edit],
                await runtime.retained_reaction_roots(),
            )
            assert candidate.records[3].ref != runtime.active_composition.records[3].ref
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=request["base_composed_generation_id"],
                actor_ref="admin",
                operation_id=f"revalidate-{index}",
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
            archive = json.loads(runtime.active_composition.records[3].definition_bytes)
            assert archive["definitions"][1] == untouched
            assert (archive["definitions"][0]["plan_fingerprint"] != prior_plan) is (index == 3)
            with sqlite3.connect(path) as connection:
                generations = connection.execute(
                    "SELECT generation_index, configuration_generation_id FROM "
                    "reaction_configurations_v1 WHERE reaction_id='living_lights' "
                    "ORDER BY generation_index"
                ).fetchall()
            assert [row[0] for row in generations] == list(range(index + 1))
            ids.append(generations[-1][1])
            assert archive["definitions"][0]["configuration_generation_id"] == ids[-1]
            modes = {
                reaction_id: (generation_id, mode)
                for reaction_id, generation_id, mode in (
                    await runtime.frozen_reaction_authority()
                ).active_modes
            }
            assert modes["living_lights"] == (ids[-1], "notification_only")
            assert modes["new_lights"] == (
                old_ids["new_lights"],
                "authorized_awaiting_household_consent",
            )
        assert len(set(ids)) == 4
        new_profile = _layer5_add(
            next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile"),
            "z_extra_profile",
        )
        request, candidate = _successor_layer5(runtime.active_composition, [new_profile])
        await runtime.commit_successor(
            candidate,
            base_composed_generation_id=request["base_composed_generation_id"],
            actor_ref="admin",
            operation_id="unrelated-profile",
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        archive = json.loads(runtime.active_composition.records[3].definition_bytes)
        assert archive["definitions"][0]["configuration_generation_id"] == ids[-1]
        assert archive["definitions"][1] == untouched
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_roots_v1 WHERE reaction_id='living_lights'"
            ).fetchone() == (1,)
            assert connection.execute(
                "SELECT COUNT(*) FROM reaction_configurations_v1 WHERE reaction_id='living_lights'"
            ).fetchone() == (4,)
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
        with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        restored = json.loads(restarted.active_composition.records[3].definition_bytes)
        assert restored["definitions"][0]["configuration_generation_id"] == ids[-1]
        assert restored["definitions"][1] == untouched
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_reaction_replace_swap_cancels_predecessor_jobs(tmp_path, monkeypatch):
    source = routine_change_set(maximum=3600)
    first = stage_routine(source)
    runtime = await start_ha_runtime(tmp_path / "reaction-jobs.sqlite3")
    try:
        await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        active = runtime.active_composition
        owner = HAActiveCycle(
            SimpleNamespace(
                states=sample_states(), loop=asyncio.get_running_loop(), is_running=True
            ),
            runtime,
            active,
            control=NoBusControlIngress(),
        )
        try:
            edit = layer5_replace_reaction(active, "living_lights")
            _, successor = _successor_layer5(
                active, [edit], await runtime.retained_reaction_roots()
            )
            calls = []
            original = owner._routine_delay.cancel_reactions

            def observed(ids):
                calls.append(ids)
                original(ids)

            monkeypatch.setattr(owner._routine_delay, "cancel_reactions", observed)
            owner._swap_composition(
                successor,
                plan_layer2_cutover(
                    active.registry,
                    successor.registry,
                    previous_state_claims=active.producers.composition.state_claims,
                    candidate_state_claims=successor.producers.composition.state_claims,
                ),
                None,
            )
            assert calls == [frozenset({"living_lights"})]
        finally:
            await owner.aclose()
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-191/S1")
@pytest.mark.spec("CA4-180/S2")
def test_successor_reaction_replace_error_quadruples():
    source = routine_change_set()
    base = stage_routine(source)
    valid = layer5_replace_reaction(base, "living_lights")
    stale = {**valid, "expected_fingerprint": "stale"}
    _layer5_error(
        lambda: _successor_layer5(base, [stale]),
        stale,
        "conflict",
        "/expected_fingerprint",
        {},
    )
    absent = {**valid, "object_id": "absent"}
    _layer5_error(
        lambda: _successor_layer5(base, [absent]),
        absent,
        "unknown_reference",
        "/object_id",
        {},
    )
    invalid_type = {**valid, "payload": []}
    _layer5_error(
        lambda: _successor_layer5(base, [invalid_type]),
        invalid_type,
        "invalid_type",
        None,
        {},
    )
    guard = next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile")
    unsupported = {**guard, "operation": "rename"}
    _layer5_error(
        lambda: _successor_layer5(base, [unsupported]),
        unsupported,
        "unsupported",
        "/operation",
        {},
    )
    invalid_guard = copy.deepcopy(valid)
    invalid_guard["payload"]["canonical_descriptor_configuration"]["guard_profile_id"] = "missing"
    _layer5_error(
        lambda: _successor_layer5(base, [invalid_guard]),
        invalid_guard,
        "unknown_reference",
        "/guard_profile_id",
        {"reference_kind": "guard_profile"},
    )


@pytest.mark.spec("CA4-180/S2")
@given(
    st.sampled_from(("reaction_descriptor_id", "subject", "bundle", "guard_profile_id")),
    st.sampled_from((None, 7, [], {})),
)
def test_successor_reaction_replace_payload_pointer_fuzz(field, replacement):
    base = stage_routine(routine_change_set())
    edit = layer5_replace_reaction(base, "living_lights")
    edit["payload"][field] = replacement
    try:
        _successor_layer5(base, [edit])
    except StagingFailure as failure:
        assert failure.owner_layer == "layer5"
        assert failure.object_kind == "reaction"
        assert failure.object_id == "living_lights"
        assert failure.code in (
            "required",
            "invalid_type",
            "invalid_value",
            "out_of_range",
            "unknown_reference",
            "unsupported",
        )
    else:
        pytest.fail(f"invalid Reaction replace payload was accepted: {field}")


@pytest.mark.spec("CA4-191/S1")
@pytest.mark.spec("CA4-180/S2")
def test_successor_layer5_add_error_quadruples():
    source = routine_change_set()
    base = stage_routine(source)
    reaction = next(e for e in source["edits"] if e["object_kind"] == "reaction")
    duplicate = _layer5_add(reaction)
    _layer5_error(
        lambda: decode_successor_change_set(
            {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [duplicate],
            },
            base,
        ),
        duplicate,
        "duplicate",
        None,
        {},
    )
    saved_profile = _layer5_add(
        next(e for e in source["edits"] if e["object_kind"] == "guard_profile")
    )
    _layer5_error(
        lambda: decode_successor_change_set(
            {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [saved_profile],
            },
            base,
        ),
        saved_profile,
        "duplicate",
        None,
        {},
    )
    fingerprinted = {
        **_layer5_add(reaction, "new_lights"),
        "expected_fingerprint": "old",
    }
    _layer5_error(
        lambda: decode_successor_change_set(
            {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [fingerprinted],
            },
            base,
        ),
        fingerprinted,
        "invalid_value",
        None,
        {},
    )
    missing = _layer5_add(reaction, "new_lights")
    missing["payload"]["canonical_descriptor_configuration"]["guard_profile_id"] = "absent"
    _layer5_error(
        lambda: _successor_layer5(base, [missing]),
        missing,
        "unknown_reference",
        "/guard_profile_id",
        {"reference_kind": "guard_profile"},
    )


@pytest.mark.spec("CA4-180/S2")
def test_successor_layer5_rejects_recompiled_saved_bytes_with_valid_archive_ref():
    source = routine_change_set()
    base = stage_routine(source)
    archive = json.loads(base.records[3].definition_bytes)
    archive["definitions"][0]["plan_fingerprint"] = "wrong"
    encoded = canonical_json_bytes(archive)
    digest = sha256(encoded).hexdigest()
    stored = StoredLayerDefinition(
        LayerGenerationRef("layer5", f"layer5-{digest}", digest), encoded
    )
    edit = _layer5_add(
        next(e for e in source["edits"] if e["object_kind"] == "reaction"),
        "new_lights",
    )
    with pytest.raises(StagingFailure) as caught:
        stage_change_set_preview(
            base.registry,
            stored_layer5=stored,
            layer5_edits=(edit,),
            labels=reaction_descriptor_labels(),
        )
    assert (caught.value.code, caught.value.field_path) == ("conflict", None)


@pytest.mark.spec("CA4-180/S2")
def test_successor_layer5_add_preview_change_summary():
    source = routine_change_set()
    base = stage_routine(source)
    edit = _layer5_add(
        next(e for e in source["edits"] if e["object_kind"] == "guard_profile"),
        "fresh_profile",
    )
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    assert len(decoded.changes) == 1
    change = decoded.changes[0]
    assert (
        change["owner_layer"],
        change["object_kind"],
        change["object_id"],
        change["operation"],
    ) == ("layer5", "guard_profile", "fresh_profile", "add")
    assert {"field_path": "/subject/room_id", "old": None, "new": "living"} in change["fields"]
    assert {
        "field_path": "/bindings/0/capability/capability_id",
        "old": None,
        "new": "occupancy",
    } in change["fields"]


@pytest.mark.spec("CA4-180/S2")
def test_successor_layer5_add_guard_and_reaction_in_one_change_set():
    source = routine_change_set()
    initial = {
        **source,
        "edits": [edit for edit in source["edits"] if edit["owner_layer"] == "layer2"],
    }
    base = stage_change_set_preview(
        stage_first_start_change_set(initial, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    )
    edits = [edit for edit in source["edits"] if edit["owner_layer"] == "layer5"]
    request, candidate = _successor_layer5(base, edits)
    assert len(request["edits"]) == 2
    archive = json.loads(candidate.records[3].definition_bytes)
    assert [item["guard_profile_id"] for item in archive["guard_profiles"]] == ["living_occupancy"]
    assert [item["reaction_id"] for item in archive["definitions"]] == ["living_lights"]


def test_successor_guard_profile_replace_and_remove_use_exact_fingerprint():
    source = routine_change_set()
    base = stage_routine(source)
    archive = json.loads(base.records[3].definition_bytes)
    guard = archive["guard_profiles"][0]
    fingerprint = object_definition_fingerprint("guard_profile", guard)
    changed = encode_layer5_definition("guard_profile", guard)
    edit = {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": guard["guard_profile_id"],
        "operation": "replace",
        "expected_fingerprint": fingerprint,
        "payload": changed,
    }
    request, candidate = _successor_layer5(base, [edit])
    updated = json.loads(candidate.records[3].definition_bytes)
    assert encode_layer5_definition("guard_profile", updated["guard_profiles"][0]) == changed
    assert request["edits"][0]["expected_fingerprint"] == fingerprint
    stale = {**edit, "expected_fingerprint": "stale"}
    _layer5_error(
        lambda: _successor_layer5(base, [stale]),
        stale,
        "conflict",
        "/expected_fingerprint",
        {},
    )
    reaction = archive["definitions"][0]
    remove_reaction = {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": reaction["reaction_id"],
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("reaction", reaction),
        "payload": None,
    }
    remove_guard = {**edit, "operation": "remove", "payload": None}
    _, removed = _successor_layer5(base, [remove_guard, remove_reaction])
    result = json.loads(removed.records[3].definition_bytes)
    assert result.get("guard_profiles", []) == []
    assert result.get("definitions", []) == []


@pytest.mark.spec("CA4-207/S1")
@pytest.mark.spec("CA4-207/S9")
def test_replaced_used_guard_profile_previews_breaking_reaction():
    base = stage_routine(routine_change_set())
    guard = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    changed = encode_layer5_definition("guard_profile", guard)
    changed["bindings"] = []
    edit = {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": guard["guard_profile_id"],
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("guard_profile", guard),
        "payload": changed,
    }
    _request, candidate = _successor_layer5(base, [edit])
    assert ("layer5", "living_lights", "breaking", "guard profile") in {
        (entry.layer, entry.consumer_id, entry.classification, entry.cause)
        for entry in candidate.impact.entries
    }
    assert "layer5:living_lights" in candidate.current_invalidated


def _two_reaction_profile_change():
    source = routine_change_set()
    reaction = next(edit for edit in source["edits"] if edit["object_kind"] == "reaction")
    source["edits"].append(_layer5_add(reaction, "second_lights"))
    base = stage_routine(source)
    guard = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    changed = encode_layer5_definition("guard_profile", guard)
    changed["bindings"] = []
    return base, {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": guard["guard_profile_id"],
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("guard_profile", guard),
        "payload": changed,
    }


@pytest.mark.spec("CA4-207/S1")
@pytest.mark.spec("CA4-207/S8")
def test_profile_replace_marks_each_unchanged_reaction_breaking():
    base, edit = _two_reaction_profile_change()
    _request, candidate = _successor_layer5(base, [edit])
    assert {
        (entry.consumer_id, entry.classification, entry.cause) for entry in candidate.impact.entries
    } == {
        ("living_lights", "breaking", "guard profile"),
        ("second_lights", "breaking", "guard profile"),
    }
    assert candidate.current_invalidated == frozenset(
        {"layer5:living_lights", "layer5:second_lights"}
    )


@pytest.mark.spec("CA4-207/S1")
def test_profile_replace_skips_already_invalidated_reaction():
    base, successor_edit = _two_reaction_profile_change()
    guard = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    changed_definition = {**guard["definition"], "bindings": []}
    entries = compare_reaction_consumer_impacts(
        base.records[3],
        base.registry,
        base.semantic,
        base.registry,
        base.semantic,
        directly_edited_ids=frozenset(),
        impacted_layer4_ids=frozenset(),
        invalidated_ids=frozenset({"layer5:living_lights"}),
        replaced_guard_profiles={"living_occupancy": changed_definition},
    )
    assert [(entry.consumer_id, entry.cause) for entry in entries] == [
        ("second_lights", "guard profile")
    ]


@pytest.mark.spec("CA4-207/S3")
@pytest.mark.spec("CA4-207/S9")
def test_profile_replace_with_both_revalidations_keeps_reactions_in_trial():
    base, profile_edit = _two_reaction_profile_change()
    edits = [
        profile_edit,
        layer5_replace_reaction(base, "living_lights"),
        layer5_replace_reaction(base, "second_lights"),
    ]
    _request, candidate = _successor_layer5(base, edits)
    assert candidate.replaced_reaction_ids == frozenset({"living_lights", "second_lights"})
    assert candidate.impact.entries == ()
    assert candidate.current_invalidated == frozenset()
    assert {
        item["execution_mode"]
        for item in json.loads(candidate.records[3].definition_bytes)["definitions"]
    } == {"notification_only"}


@pytest.mark.spec("CA4-207/S4")
def test_failing_revalidation_is_bound_to_its_reaction():
    base, profile_edit = _two_reaction_profile_change()
    failing = layer5_replace_reaction(base, "living_lights")
    failing["payload"]["canonical_descriptor_configuration"]["trigger"]["fact_type"] = (
        "missing_fact"
    )
    other = layer5_replace_reaction(base, "second_lights")
    with pytest.raises(StagingFailure) as caught:
        _successor_layer5(base, [profile_edit, failing, other])
    assert (caught.value.owner_layer, caught.value.object_kind, caught.value.object_id) == (
        "layer5",
        "reaction",
        "living_lights",
    )
    _request, candidate = _successor_layer5(base, [profile_edit, other])
    assert candidate.replaced_reaction_ids == frozenset({"second_lights"})
    assert candidate.current_invalidated == frozenset({"layer5:living_lights"})


@pytest.mark.spec("CA4-207/S8")
def test_identical_guard_profile_replacement_does_not_break_reaction():
    base, edit = _two_reaction_profile_change()
    guard = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    edit["payload"] = encode_layer5_definition("guard_profile", guard)
    _request, candidate = _successor_layer5(base, [edit])
    assert candidate.impact.entries == ()
    assert candidate.current_invalidated == frozenset()


@pytest.mark.spec("CA4-207/S8")
def test_unused_guard_profile_replacement_has_no_reaction_impact():
    source = routine_change_set()
    guard_add = next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile")
    source["edits"].append(_layer5_add(guard_add, "spare_guard"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    guard = next(
        item
        for item in json.loads(base.records[3].definition_bytes)["guard_profiles"]
        if item["guard_profile_id"] == "spare_guard"
    )
    changed = encode_layer5_definition("guard_profile", guard)
    changed["bindings"] = []
    edit = {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": "spare_guard",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("guard_profile", guard),
        "payload": changed,
    }
    _request, candidate = _successor_layer5(base, [edit])
    assert candidate.impact.entries == ()
    assert candidate.current_invalidated == frozenset()


@pytest.mark.spec("CA4-207/S2")
@pytest.mark.spec("CA4-207/S3")
@pytest.mark.asyncio
@pytest.mark.parametrize("adopt", [False, True])
async def test_committed_profile_change_invalidates_only_unadopted_reactions(tmp_path, adopt):
    base, profile_edit = _two_reaction_profile_change()
    runtime = await start_ha_runtime(tmp_path / "profile-adoption.sqlite3")
    try:
        await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint="initial-profile",
            reviewed_fingerprint=base.impact.fingerprint,
        )
        edits = [profile_edit]
        if adopt:
            edits.extend(
                layer5_replace_reaction(runtime.active_composition, reaction_id)
                for reaction_id in ("living_lights", "second_lights")
            )
        candidate = await _commit_layer5(runtime, edits, "profile-change")
        expected = (
            frozenset() if adopt else frozenset({"layer5:living_lights", "layer5:second_lights"})
        )
        assert candidate.current_invalidated == expected
        assert runtime.active_composition.current_invalidated == expected
        if adopt:
            assert {
                item["execution_mode"]
                for item in json.loads(runtime.active_composition.records[3].definition_bytes)[
                    "definitions"
                ]
            } == {"notification_only"}
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-207/S9")
@pytest.mark.asyncio
async def test_validate_edit_accepts_profile_first_then_reaction_revalidations(monkeypatch):
    base, profile_edit = _two_reaction_profile_change()

    class WebsocketAPI:
        Required = staticmethod(lambda key: key)

        def websocket_command(self, _schema):
            return lambda handler: handler

        def async_response(self, handler):
            return handler

        def require_admin(self, handler):
            return handler

        def async_register_command(self, _hass, handler):
            self.handler = handler

    class Connection:
        def __init__(self):
            self.user = SimpleNamespace(is_admin=True)
            self.results = []
            self.errors = []

        def send_result(self, message_id, result):
            self.results.append((message_id, result))

        def send_error(self, message_id, code, message):
            self.errors.append((message_id, code, message))

    async def no_consent():
        return ()

    async def roots():
        return _in_memory_roots(base)

    api = WebsocketAPI()
    monkeypatch.setattr(change_set_websocket, "import_module", lambda _name: api)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    monkeypatch.setattr(change_set_snapshot, "import_module", lambda _name: area_registry)
    hass = SimpleNamespace(states=sample_states())
    runtime = SimpleNamespace(
        stored_composition=None,
        active_composition=base,
        consent_authority_person_ids=no_consent,
        retained_reaction_roots=roots,
    )
    change_set_websocket.register_validate_edit_websocket(hass, runtime)
    reaction_edits = [
        layer5_replace_reaction(base, reaction_id)
        for reaction_id in ("living_lights", "second_lights")
    ]
    for index, edits in enumerate(([profile_edit], [profile_edit, *reaction_edits]), start=1):
        connection = Connection()
        await api.handler(
            hass,
            connection,
            {
                "id": index,
                "edit": profile_edit,
                "change_set": {
                    "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                    "edits": sorted(
                        edits,
                        key=lambda edit: (
                            edit["owner_layer"],
                            edit["object_kind"],
                            edit["object_id"],
                        ),
                    ),
                },
            },
        )
        assert connection.errors == []
        assert connection.results == [(index, {"errors": []})]


def test_unreferenced_guard_profile_can_move_to_another_staged_room():
    source = routine_change_set()
    original_guard = next(
        edit for edit in source["edits"] if edit["object_kind"] == "guard_profile"
    )
    source["edits"].append(_layer5_add(original_guard, "spare_guard"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source, area_names={"living": "Living", "other": "Other"})
    archive = json.loads(base.records[3].definition_bytes)
    guard = next(
        item for item in archive["guard_profiles"] if item["guard_profile_id"] == "spare_guard"
    )
    moved_guard = encode_layer5_definition("guard_profile", guard)
    moved_guard["subject"] = {
        "scope": "room",
        "room_id": "other",
        "zone_id": None,
        "room_ids": None,
    }
    edits = [
        {
            "owner_layer": "layer5",
            "object_kind": "guard_profile",
            "object_id": guard["guard_profile_id"],
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", guard),
            "payload": moved_guard,
        },
    ]
    _, candidate = _successor_layer5(base, edits)
    updated = json.loads(candidate.records[3].definition_bytes)
    spare = next(
        item for item in updated["guard_profiles"] if item["guard_profile_id"] == "spare_guard"
    )
    assert spare["definition"]["subject"]["room_id"] == "other"
    assert updated["definitions"] == archive["definitions"]


def test_guard_profile_removal_keeps_another_profile_and_its_reaction():
    source = routine_change_set()
    guard = next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile")
    source["edits"].append(_layer5_add(guard, "a_spare"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    archive = json.loads(base.records[3].definition_bytes)
    spare = next(
        item for item in archive["guard_profiles"] if item["guard_profile_id"] == "a_spare"
    )
    edit = {
        "owner_layer": "layer5",
        "object_kind": "guard_profile",
        "object_id": "a_spare",
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("guard_profile", spare),
        "payload": None,
    }
    _, candidate = _successor_layer5(base, [edit])
    result = json.loads(candidate.records[3].definition_bytes)
    assert [item["guard_profile_id"] for item in result["guard_profiles"]] == ["living_occupancy"]
    assert [item["reaction_id"] for item in result["definitions"]] == ["living_lights"]
    restaged = restage_routine_reactions_with_invalidated(
        base.records[3],
        base.registry,
        base.semantic,
        reaction_descriptor_labels(),
        (edit,),
        frozenset(),
        frozenset(),
        frozenset(),
        frozenset({"living_lights"}),
        frozenset(),
    )
    retained = json.loads(restaged.record.definition_bytes)
    assert [item["guard_profile_id"] for item in retained["guard_profiles"]] == ["living_occupancy"]
    assert retained["definitions"] == archive["definitions"]


def test_guard_profile_id_can_equal_reaction_id_during_reaction_replace():
    source = routine_change_set()
    guard = next(edit for edit in source["edits"] if edit["object_kind"] == "guard_profile")
    source["edits"].append(_layer5_add(guard, "living_lights"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    base = stage_routine(source)
    edit = layer5_replace_reaction(base, "living_lights")
    _, candidate = _successor_layer5(base, [edit])
    archive = json.loads(candidate.records[3].definition_bytes)
    assert [item["guard_profile_id"] for item in archive["guard_profiles"]] == [
        "living_lights",
        "living_occupancy",
    ]


@pytest.mark.spec("CA4-180/S2")
@settings(deadline=None)
@given(st.text(max_size=12), st.text(max_size=12))
def test_successor_layer5_add_edit_pointer_fuzz(kind, object_id):
    source = routine_change_set()
    base = stage_routine(source)
    edit = _layer5_add(next(e for e in source["edits"] if e["object_kind"] == "reaction"))
    edit["object_kind"] = kind
    edit["object_id"] = object_id
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    if kind not in ("reaction", "guard_profile"):
        _layer5_error(
            lambda: decode_successor_change_set(request, base),
            edit,
            "unsupported",
            "/object_kind",
            {},
        )


def _fingerprint(kind, value):
    return object_definition_fingerprint(kind, value)


_ID_FIELDS = {
    "room": "room_id",
    "sensor": "sensor_id",
    "fusion_rule": "fusion_id",
    "actuator": "actuator_id",
    "person": "ha_person_id",
}


def _add(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {**payload, _ID_FIELDS[kind]: object_id},
    }


def _payload(kind, original):
    if kind == "person":
        return {"ha_person_id": "p", "household_role": "resident", "ha_user_id": "u"}
    if kind == "actuator":
        payload = copy.deepcopy(
            next(e["payload"] for e in lab_change_set()["edits"] if e["object_kind"] == kind)
        )
        payload.setdefault("opening_id", None)
        payload.setdefault("is_external", None)
        payload.setdefault("display_name", None)
        payload.setdefault("actuator_role", None)
        payload.setdefault("device_id", None)
        payload.setdefault("hold_duration", None)
        payload.setdefault("power_recovery_policy", "never")
        payload["where"] = {**payload["where"], "zone_id": None, "room_ids": None}
        return payload
    return next(e["payload"] for e in original["edits"] if e["object_kind"] == kind)


def _base_with_actuator():
    original = with_admin_copy(physical_room_change_set())
    original["edits"] = [item for item in original["edits"] if item["object_kind"] != "opening"]
    return stage_change_set_preview(
        stage_first_start_change_set(original, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    ), original


@pytest.mark.parametrize(
    ("object_id", "kind", "supported"),
    [
        ("actuator_defaults", "actuator_defaults", True),
        (17, "actuator_defaults", False),
        ("actuator_defaults", "unknown_kind", False),
    ],
)
def test_successor_kind_gate_mcdc(object_id, kind, supported):
    base, _ = _base_with_actuator()
    edit = {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"hold_duration": {"seconds": 600}},
    }
    change_set = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    if supported:
        assert decode_successor_change_set(
            change_set, base
        ).definitions.actuator_defaults == ActuatorDefaults(Window(600))
    else:
        with pytest.raises(StagingFailure) as caught:
            decode_successor_change_set(change_set, base)
        binding = (None, None, None) if type(object_id) is int else ("layer2", kind, object_id)
        assert (
            caught.value.code,
            caught.value.field_path,
            caught.value.owner_layer,
            caught.value.object_kind,
            caught.value.object_id,
        ) == ("unsupported", "/object_kind", *binding)


@pytest.mark.spec("CA4-239/S2")
def test_actuator_defaults_edits_do_not_change_existing_actuator():
    base, _ = _base_with_actuator()
    before = tuple(base.registry.actuators.actuators)
    edit = {
        "owner_layer": "layer2",
        "object_kind": "actuator_defaults",
        "object_id": "actuator_defaults",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {"hold_duration": {"seconds": 600}},
    }
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    assert decoded.definitions.actuator_defaults == ActuatorDefaults(Window(600))
    assert decoded.definitions.actuators == before
    updated = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )
    replacement = {
        **edit,
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint(
            "actuator_defaults", ActuatorDefaults(Window(600))
        ),
        "payload": {"hold_duration": {"seconds": 900}},
    }
    revised = decode_successor_change_set(
        {
            "base_composed_generation_id": updated.producers.manifest.composed_generation_id,
            "edits": [replacement],
        },
        updated,
    )
    assert revised.definitions.actuator_defaults == ActuatorDefaults(Window(900))
    assert revised.definitions.actuators == before


@pytest.mark.spec("CA4-239/S3")
def test_actuator_hold_replace_does_not_change_house_default():
    base, original = _base_with_actuator()
    previous = base.registry.actuators.actuators[0]
    payload = _payload("actuator", original)
    payload["actuator_id"] = previous.actuator_id
    payload["hold_duration"] = {"seconds": 120}
    edit = {
        "owner_layer": "layer2",
        "object_kind": "actuator",
        "object_id": previous.actuator_id,
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("actuator", previous),
        "payload": payload,
    }
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        base,
    )
    assert decoded.definitions.actuator_defaults is None
    assert next(
        item for item in decoded.definitions.actuators if item.actuator_id == previous.actuator_id
    ).hold_duration == Window(120)
    assert all(
        item == old
        for item in decoded.definitions.actuators
        for old in base.registry.actuators.actuators
        if item.actuator_id == old.actuator_id and item.actuator_id != previous.actuator_id
    )


def _base_with_person():
    base, original = successor_base()
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [_add("person", "p", _payload("person", original))],
    }
    decoded = decode_successor_change_set(request, base)
    return stage_change_set_preview(
        stage_decoded_change_set(decoded, with_person=True),
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )


def _person(base):
    return next(person for person in base.registry.persons.persons if person.ha_person_id == "p")


def _s1b_case(kind, operation):
    base, original = _base_with_actuator() if kind == "actuator" else successor_base()
    object_id = {
        "sensor": "motion",
        "fusion_rule": "living_motion_copy",
        "actuator": "lamp",
    }[kind]
    previous = getattr(
        base.registry,
        {"sensor": "sensors", "fusion_rule": "fusions", "actuator": "actuators"}[kind],
    ).by_id[object_id]
    payload = copy.deepcopy(
        next(
            e["payload"]
            for e in original["edits"]
            if e["object_kind"] == kind and e["object_id"] == object_id
        )
    )
    if operation == "replace":
        if kind == "sensor":
            payload["correlation_group"] = "pir-updated"
        elif kind == "fusion_rule":
            payload["stability"]["to_false"] = {"seconds": 0.08}
        else:
            payload["hold_duration"] = {"seconds": 60}
    else:
        payload = None
    return base, original, successor_edit(kind, object_id, previous, operation, payload)


def _assert_failure(base, edit, code, path, params=None, *, consent_authority_person_ids=()):
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    with pytest.raises(StagingFailure) as caught:
        decode_successor_change_set(
            request, base, consent_authority_person_ids=consent_authority_person_ids
        )
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        code,
        path,
        params or {},
    )
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        edit["owner_layer"],
        edit["object_kind"],
        edit["object_id"],
    )


def _spatial_payload(kind, object_id):
    if kind == "zone":
        return {"zone_id": object_id, "display_name": "Living zone", "room_ids": ["living"]}
    return {
        "opening_id": object_id,
        "room_id": "living",
        "type": "window",
        "orientation": "east",
        "other_side": "outside",
        "display_name": None,
    }


def _spatial_base(kind):
    source = physical_room_change_set()
    source["edits"] = [edit for edit in source["edits"] if edit["object_kind"] != "actuator"]
    if kind == "zone":
        source["edits"] = [edit for edit in source["edits"] if edit["object_kind"] != "opening"]
        source["edits"].append(_add_spatial("zone", "living_zone"))
        source["edits"].sort(
            key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
        )
    base = stage_change_set_preview(
        stage_first_start_change_set(source, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    )
    return base


def _add_spatial(kind, object_id):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": _spatial_payload(kind, object_id),
    }


def _spatial_request(base, edit):
    return {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }


@pytest.mark.spec("CA4-238/S3")
def test_first_start_accepts_zone_with_exterior_room():
    source = physical_room_change_set()
    source["edits"] = [edit for edit in source["edits"] if edit["object_kind"] != "actuator"]
    source["edits"].append(_add_spatial("zone", "living_zone"))
    source["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    candidate = stage_first_start_change_set(
        source,
        area_names={},
        states=sample_states(),
        room_answers={"living": {"/enclosure": "exterior"}},
    )
    assert candidate.zones.by_id["living_zone"].room_ids == frozenset({"living"})


def test_first_start_zone_id_mismatch_is_bound_to_edit():
    edit = _add_spatial("zone", "living_zone")
    edit["payload"]["zone_id"] = "other"
    with pytest.raises(StagingFailure) as caught:
        decode_change_set({"base_composed_generation_id": None, "edits": [edit]})
    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == ("conflict", "/zone_id", {}, "layer2", "zone", "living_zone")


@pytest.mark.parametrize("kind", ("zone", "opening"))
@pytest.mark.parametrize("operation", ("add", "replace", "remove"))
def test_successor_spatial_edits(kind, operation):
    base = successor_base()[0] if operation == "add" else _spatial_base(kind)
    object_id = (
        "new_" + kind if operation == "add" else ("living_zone" if kind == "zone" else "window")
    )
    previous = (
        None
        if operation == "add"
        else (
            base.registry.zones.by_id[object_id]
            if kind == "zone"
            else base.registry.topology.by_opening_id[object_id]
        )
    )
    payload = None if operation == "remove" else _spatial_payload(kind, object_id)
    if operation == "replace":
        payload["display_name"] = "Updated spatial object"
    edit = (
        _add_spatial(kind, object_id)
        if operation == "add"
        else successor_edit(kind, object_id, previous, operation, payload)
    )
    decoded = decode_successor_change_set(_spatial_request(base, edit), base)
    definitions = decoded.definitions.zones if kind == "zone" else decoded.definitions.openings
    assert any(getattr(item, kind + "_id") == object_id for item in definitions) == (
        operation != "remove"
    )


@pytest.mark.parametrize("kind", ("zone", "opening"))
def test_successor_spatial_fences_and_identity(kind):
    base = _spatial_base(kind)
    object_id = "living_zone" if kind == "zone" else "window"
    previous = (
        base.registry.zones.by_id[object_id]
        if kind == "zone"
        else base.registry.topology.by_opening_id[object_id]
    )
    edit = successor_edit(kind, object_id, previous, "replace", _spatial_payload(kind, object_id))
    _assert_failure(
        base, {**edit, "expected_fingerprint": "stale"}, "conflict", "/expected_fingerprint"
    )
    _assert_failure(
        base,
        {**edit, "payload": {**edit["payload"], kind + "_id": "wrong"}},
        "conflict",
        "/" + kind + "_id",
    )
    _assert_failure(base, _add_spatial(kind, object_id), "duplicate", "/" + kind + "_id")


@pytest.mark.spec("CA4-255/S10")
def test_removing_derived_room_is_conflict_even_when_referenced_by_zone():
    base = _spatial_base("zone")
    edit = successor_edit("room", "living", base.registry.rooms.by_id["living"], "remove", None)
    _assert_failure(base, edit, "conflict", "/object_kind")


@pytest.mark.parametrize(
    ("layer", "kind", "object_id", "unsupported"),
    (
        ("layer5", "reaction", "new", False),
        ("layer5", "unlisted", "new", True),
        ("layer6", "recipient", "new", False),
        ("layer6", "unlisted", "new", True),
        ("layer2", "zone", "new", False),
        ("layer2", "unlisted", "new", True),
        ("layer2", "zone", 7, True),
    ),
)
def test_successor_kind_admission_mcdc(layer, kind, object_id, unsupported):
    base = successor_base()[0]
    edit = {
        "owner_layer": layer,
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": None,
    }
    try:
        decode_successor_change_set(_spatial_request(base, edit), base)
    except StagingFailure as failure:
        assert (
            (failure.code, failure.field_path) == ("unsupported", "/object_kind")
        ) is unsupported
    else:
        assert not unsupported


@pytest.mark.parametrize("kind", tuple(kind for kind in _ID_FIELDS if kind != "room"))
def test_successor_add_accepts_each_layer2_kind(kind):
    base, original = successor_base()
    edit = _add(kind, "new_" + kind, _payload(kind, original))
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        base,
    )
    assert len(decoded.changes) == 1
    change = decoded.changes[0]
    assert (change["object_kind"], change["object_id"], change["operation"]) == (
        kind,
        edit["object_id"],
        "add",
    )
    assert change["owner_layer"] == "layer2"
    assert change["fields"] and all(field["old"] is None for field in change["fields"])
    inventory = getattr(
        decoded.definitions,
        {
            "room": "rooms",
            "sensor": "sensors",
            "fusion_rule": "fusions",
            "actuator": "actuators",
            "person": "persons",
        }[kind],
    )
    assert edit["object_id"] in {getattr(item, _ID_FIELDS[kind]) for item in inventory}


@pytest.mark.parametrize("kind", tuple(kind for kind in _ID_FIELDS if kind != "room"))
def test_successor_add_rejections_are_typed_and_bound(kind):
    base, original = successor_base()
    payload = _payload(kind, original)
    edit = _add(kind, "new_" + kind, payload)
    _assert_failure(base, {**edit, "expected_fingerprint": "stale"}, "invalid_value", None)
    mismatch = {**edit, "payload": {**edit["payload"], _ID_FIELDS[kind]: "other"}}
    _assert_failure(base, mismatch, "conflict", "/" + _ID_FIELDS[kind])
    if kind in ("actuator", "person"):
        # These inventories are empty in successor_base; stage an add as the next base.
        from custom_components.heima.v3.runtime.change_set_staging import (
            stage_change_set,
        )
        from custom_components.heima.v3.runtime.registry_candidate import (
            RegistryHASnapshot,
        )

        if kind == "actuator":
            edit = {
                **edit,
                "payload": {
                    **edit["payload"],
                    "where": {
                        "scope": "room",
                        "room_id": "living",
                        "zone_id": None,
                        "room_ids": None,
                    },
                },
            }
        staged = stage_change_set(
            decode_successor_change_set(
                {
                    "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                    "edits": [edit],
                },
                base,
            ),
            RegistryHASnapshot(
                {},
                (HAPersonSource("new_person", "person.new_person", 0),),
                frozenset({"u"}),
                frozenset(),
                {"light.heima_v3_light": "Heima V3 light"},
                {"sensor.illuminance": "lx"},
            ),
        )
        base = stage_change_set_preview(
            staged,
            stored_layer5=base.records[3],
            base_composed_generation_id=base.producers.manifest.composed_generation_id,
            labels=reaction_descriptor_labels(),
        )
        present = edit
    else:
        present = _add(kind, payload[_ID_FIELDS[kind]], payload)
    _assert_failure(
        base,
        present,
        "duplicate",
        None if kind == "actuator" else "/" + _ID_FIELDS[kind],
    )
    _assert_failure(
        base,
        {**edit, "payload": None},
        "invalid_type",
        None,
    )


@pytest.mark.spec("CA4-180/S1")
def test_successor_actuator_add_rejects_invalid_hold_scope_at_field():
    base, original = successor_base()
    edit = _add("actuator", "new_actuator", _payload("actuator", original))
    edit["payload"]["channels"][0]["hold_scope"] = "outside"
    _assert_failure(base, edit, "invalid_value", "/channels/0/hold_scope")


@pytest.mark.parametrize(
    ("kind", "operation"),
    (("room", "unsupported_operation"),),
)
def test_successor_rejects_operations_outside_this_slice(kind, operation):
    base, _ = successor_base()
    edit = {
        **_add(kind, "new_" + kind, asdict(base.registry.rooms.by_id["living"])),
        "operation": operation,
    }
    _assert_failure(base, edit, "unsupported", "/operation")


def _payload_pointers(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _payload_pointers(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _payload_pointers(item, f"{path}/{index}")
    if path:
        yield path


@pytest.mark.parametrize("kind", tuple(kind for kind in _ID_FIELDS if kind != "room"))
def test_successor_add_payload_mutations_never_escape_unbound(kind):
    base, original = successor_base()
    seed = _add(kind, "new_" + kind, _payload(kind, original))
    tried = 0
    for pointer in _payload_pointers(seed["payload"]):
        for replacement in (None, 7, [], {}):
            edit = copy.deepcopy(seed)
            *parents, last = pointer.strip("/").split("/")
            target = edit["payload"]
            for part in parents:
                target = target[int(part)] if isinstance(target, list) else target[part]
            target[int(last) if isinstance(target, list) else last] = replacement
            request = {
                "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                "edits": [edit],
            }
            tried += 1
            try:
                decode_successor_change_set(request, base)
            except StagingFailure as failure:
                assert (
                    failure.owner_layer,
                    failure.object_kind,
                    failure.object_id,
                ) == ("layer2", kind, edit["object_id"]), (kind, pointer, replacement)
            except Exception as error:  # noqa: BLE001 - guard catches escaped decoder errors
                pytest.fail(f"untyped {type(error).__name__}: {kind} {pointer} {replacement}")
    assert tried > 10


_S1B_PAIRS = (
    ("sensor", "replace"),
    ("fusion_rule", "replace"),
    ("actuator", "replace"),
    ("actuator", "remove"),
)


@pytest.mark.parametrize(("kind", "operation"), _S1B_PAIRS)
@pytest.mark.asyncio
async def test_successor_s1b_commits_updated_inventory(kind, operation, tmp_path):
    base, original, edit = _s1b_case(kind, operation)
    runtime = await start_ha_runtime(tmp_path / "s1b.sqlite3")
    try:
        first = await runtime.commit_first_start(
            base,
            actor_ref="admin",
            operation_id="initial",
            change_set_fingerprint=fingerprint_change_set(original),
            reviewed_fingerprint=base.impact.fingerprint,
        )
        request = {
            "base_composed_generation_id": first.composed_generation_id,
            "edits": [edit],
        }
        decoded = decode_successor_change_set(request, runtime.active_composition)
        candidate = stage_change_set_preview(
            stage_decoded_change_set(decoded),
            stored_layer5=base.records[3],
            active=base,
            base_composed_generation_id=first.composed_generation_id,
            labels=reaction_descriptor_labels(),
        )
        committed = await runtime.commit_successor(
            candidate,
            base_composed_generation_id=first.composed_generation_id,
            actor_ref="admin",
            operation_id="s1b-" + kind + "-" + operation,
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        assert committed.previous_composed_generation_id == first.composed_generation_id
        inventory = getattr(
            runtime.active_composition.registry,
            {"sensor": "sensors", "fusion_rule": "fusions", "actuator": "actuators"}[kind],
        ).by_id
        if operation == "remove":
            assert edit["object_id"] not in inventory
        else:
            expected = getattr(
                candidate.registry,
                {
                    "sensor": "sensors",
                    "fusion_rule": "fusions",
                    "actuator": "actuators",
                }[kind],
            ).by_id[edit["object_id"]]
            assert inventory[edit["object_id"]] == expected
            assert _fingerprint(kind, inventory[edit["object_id"]]) != edit["expected_fingerprint"]
        assert decoded.changes[0]["operation"] == operation
    finally:
        await runtime.aclose()


@pytest.mark.parametrize(("kind", "operation"), _S1B_PAIRS)
def test_successor_s1b_rejections_are_typed_and_bound(kind, operation):
    base, _original, edit = _s1b_case(kind, operation)
    _assert_failure(
        base,
        {**edit, "expected_fingerprint": "stale"},
        "conflict",
        "/expected_fingerprint",
    )
    absent = {**edit, "object_id": "absent"}
    _assert_failure(base, absent, "unknown_reference", "/object_id")
    if operation == "replace":
        mismatch = {
            **edit,
            "payload": {**edit["payload"], _ID_FIELDS[kind]: "different"},
        }
        _assert_failure(base, mismatch, "conflict", "/" + _ID_FIELDS[kind])
        _assert_failure(
            base,
            {**edit, "payload": None},
            "invalid_type",
            None,
        )
    else:
        _assert_failure(
            base,
            {**edit, "payload": {"actuator_id": "lamp"}},
            "invalid_value",
            "/payload",
        )


@pytest.mark.parametrize("kind", ("sensor", "fusion_rule", "actuator", "person"))
def test_successor_replace_payload_mutations_never_escape_unbound(kind):
    if kind == "person":
        base = _base_with_person()
        person = _person(base)
        seed = successor_edit(
            kind,
            "p",
            person,
            "replace",
            {"ha_person_id": "p", "household_role": "resident", "ha_user_id": "other"},
        )
    else:
        base, _original, seed = _s1b_case(kind, "replace")
    tried = 0
    for pointer in _payload_pointers(seed["payload"]):
        for replacement in (None, 7, [], {}):
            edit = copy.deepcopy(seed)
            *parents, last = pointer.strip("/").split("/")
            target = edit["payload"]
            for part in parents:
                target = target[int(part)] if isinstance(target, list) else target[part]
            target[int(last) if isinstance(target, list) else last] = replacement
            tried += 1
            try:
                decode_successor_change_set(
                    {
                        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
                        "edits": [edit],
                    },
                    base,
                )
            except StagingFailure as failure:
                assert (
                    failure.owner_layer,
                    failure.object_kind,
                    failure.object_id,
                ) == ("layer2", kind, edit["object_id"]), (kind, pointer, replacement)
            except Exception as error:  # noqa: BLE001 - guard catches escaped decoder errors
                pytest.fail(f"untyped {type(error).__name__}: {kind} {pointer} {replacement}")
    assert tried > 10


@pytest.mark.spec("CA4-136/S1")
@pytest.mark.spec("CA4-136/S5")
@pytest.mark.parametrize(
    ("operation", "role", "user", "authority", "path"),
    (
        ("replace", "guest", "u", ("p",), "/household_role"),
        ("replace", "guest", None, ("p",), "/household_role"),
        ("replace", "resident", None, ("p",), "/ha_user_id"),
        ("remove", None, None, ("p",), None),
    ),
)
def test_authority_holder_person_edit_rejected_with_full_identity(
    operation, role, user, authority, path
):
    base = _base_with_person()
    previous = _person(base)
    payload = (
        {"ha_person_id": "p", "household_role": role, "ha_user_id": user}
        if operation == "replace"
        else None
    )
    edit = successor_edit("person", "p", previous, operation, payload)
    _assert_failure(
        base,
        edit,
        "conflict",
        path,
        {"reference_kind": "household_consent_authority"},
        consent_authority_person_ids=authority,
    )


@pytest.mark.spec("CA4-136/S4")
@pytest.mark.parametrize(
    ("operation", "role", "user"),
    (
        ("replace", "guest", "u"),
        ("replace", "resident", None),
        ("remove", None, None),
    ),
)
def test_person_edit_without_authority_is_decoded(operation, role, user):
    base = _base_with_person()
    previous = _person(base)
    payload = (
        {"ha_person_id": "p", "household_role": role, "ha_user_id": user}
        if operation == "replace"
        else None
    )
    edit = successor_edit("person", "p", previous, operation, payload)
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    assert decoded.changes[0]["operation"] == operation
    assert (
        decoded.definitions.persons[0].household_role if decoded.definitions.persons else None
    ) == role


def test_authority_holder_can_change_to_another_non_null_ha_user():
    base = _base_with_person()
    edit = successor_edit(
        "person",
        "p",
        _person(base),
        "replace",
        {"ha_person_id": "p", "household_role": "resident", "ha_user_id": "u2"},
    )
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        base,
        consent_authority_person_ids=("p",),
    )
    assert decoded.definitions.persons[0].ha_user_id == "u2"


def test_person_authority_rejection_follows_fingerprint_and_payload_validation():
    base = _base_with_person()
    previous = _person(base)
    edit = successor_edit(
        "person",
        "p",
        previous,
        "replace",
        {"ha_person_id": "p", "household_role": "guest", "ha_user_id": "u"},
    )
    _assert_failure(
        base,
        {**edit, "expected_fingerprint": "old"},
        "conflict",
        "/expected_fingerprint",
        consent_authority_person_ids=("p",),
    )
    _assert_failure(
        base,
        {**edit, "payload": None},
        "invalid_type",
        None,
        consent_authority_person_ids=("p",),
    )
    _assert_failure(
        base,
        {**edit, "object_id": "missing"},
        "unknown_reference",
        "/object_id",
        consent_authority_person_ids=("p",),
    )


@pytest.mark.asyncio
@pytest.mark.spec("CA4-136/S1")
async def test_commit_rechecks_authority_added_after_person_preview(tmp_path):
    base = _base_with_person()
    previous = _person(base)
    edit = successor_edit(
        "person",
        "p",
        previous,
        "replace",
        {"ha_person_id": "p", "household_role": "guest", "ha_user_id": "u"},
    )
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded, with_person=True),
        stored_layer5=base.records[3],
        base_composed_generation_id=request["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )
    runtime = await start_ha_runtime(tmp_path / "s1c.sqlite3")
    try:
        runtime._active_composition = base
        runtime._consent_authority_person_ids = ("p",)
        with pytest.raises(StagingFailure) as caught:
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=request["base_composed_generation_id"],
                actor_ref="admin",
                operation_id="s1c-recheck",
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        failure = caught.value
        assert (failure.code, failure.field_path, failure.params) == (
            "conflict",
            "/household_role",
            {"reference_kind": "household_consent_authority"},
        )
        assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
            "layer2",
            "person",
            "p",
        )
        assert runtime.active_composition is base
        assert (
            runtime.replay_successor(
                "s1c-recheck",
                fingerprint_change_set(request),
                "admin",
                candidate.impact.fingerprint,
            )
            is None
        )
    finally:
        await runtime.aclose()


def test_successor_sensor_remove_leaves_fusion_failure_bound_to_fusion():
    base, _original = successor_base()
    edit = successor_edit(
        "sensor", "illuminance", base.registry.sensors.by_id["illuminance"], "remove", None
    )
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    with pytest.raises(StagingFailure) as caught:
        stage_decoded_change_set(decoded)
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        "unknown_reference",
        "/inputs/0/fact_type",
        {"reference_kind": "state_producer"},
    )
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        "layer2",
        "fusion_rule",
        "living_motion_copy",
    )


def test_successor_actuator_remove_leaves_reaction_restage_failure_unbound():
    base = stage_routine(routine_change_set())
    edit = successor_edit("actuator", "lamp", base.registry.actuators.by_id["lamp"], "remove", None)
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    with pytest.raises(StagingFailure) as caught:
        stage_change_set_preview(
            stage_decoded_change_set(decoded),
            stored_layer5=base.records[3],
            base_composed_generation_id=request["base_composed_generation_id"],
            labels=reaction_descriptor_labels(),
        )
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        "unknown_reference",
        None,
        {"reference_kind": "actuator"},
    )
    assert (failure.owner_layer, failure.object_kind, failure.object_id) == (
        None,
        None,
        None,
    )


@pytest.mark.spec("CA4-167/S4")
@pytest.mark.spec("CA4-167/S6")
@pytest.mark.spec("CA4-167/S7")
@pytest.mark.asyncio
async def test_first_start_steps_commit_against_each_updated_base(tmp_path):
    original = with_admin_copy(physical_room_change_set())
    runtime = await start_ha_runtime(tmp_path / "steps.sqlite3")
    try:
        from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot

        first_manifest = await runtime.commit_system_reconciliation(
            HaInventorySnapshot(areas=(("living", None),)),
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
            base_composed_generation_id=None,
            operation_id="rooms",
        )
        first = runtime.active_composition
        assert first is not None
        assert first_manifest.previous_composed_generation_id is None
        with pytest.raises(ValueError, match="base is no longer active"):
            await runtime.commit_first_start(
                first,
                actor_ref="second-admin",
                operation_id="second-rooms",
                change_set_fingerprint=fingerprint_change_set(original),
                reviewed_fingerprint=first.impact.fingerprint,
            )
        assert runtime.active_composition.producers.manifest == first_manifest
        with pytest.raises(StagingFailure) as absent_base:
            decode_successor_change_set(
                {
                    "base_composed_generation_id": None,
                    "edits": [
                        _add("room", "new_room", asdict(first.registry.rooms.by_id["living"]))
                    ],
                },
                runtime.active_composition,
            )
        assert absent_base.value.code == "conflict"
        device_edits = [
            e for e in original["edits"] if e["object_kind"] in ("sensor", "fusion_rule")
        ]
        device_edits.append(
            _add(
                "actuator",
                "lamp",
                {
                    **_payload("actuator", original),
                    "actuator_id": "lamp",
                    "entity_id": "light.lamp",
                    "where": {
                        "scope": "room",
                        "room_id": "living",
                        "zone_id": None,
                        "room_ids": None,
                    },
                },
            )
        )
        device_edits.sort(key=lambda e: (e["owner_layer"], e["object_kind"], e["object_id"]))
        for index, edits in enumerate(
            (device_edits, [_add("person", "p", _payload("person", original))]), 1
        ):
            active = runtime.active_composition
            assert active is not None
            base_id = active.producers.manifest.composed_generation_id
            request = {"base_composed_generation_id": base_id, "edits": edits}
            decoded = decode_successor_change_set(request, active)
            candidate = stage_change_set_preview(
                stage_decoded_change_set(decoded, with_person=index == 2),
                active=active,
                stored_layer5=active.records[3],
                base_composed_generation_id=base_id,
                labels=reaction_descriptor_labels(),
            )
            committed = await runtime.commit_successor(
                candidate,
                base_composed_generation_id=base_id,
                actor_ref="admin",
                operation_id=f"step-{index}",
                change_set_fingerprint=fingerprint_change_set(request),
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
            assert committed.previous_composed_generation_id == base_id
            assert runtime.active_composition.producers.manifest == committed
        active = runtime.active_composition
        assert active.registry.sensors.by_id["motion"]
        assert active.registry.actuators.by_id["lamp"]
        assert active.registry.fusions.by_id["room_occupancy.living"]
        assert any(person.ha_person_id == "p" for person in active.registry.persons.persons)
        with pytest.raises(StagingFailure):
            decode_successor_change_set(
                {
                    "base_composed_generation_id": first_manifest.composed_generation_id,
                    "edits": [
                        _add("room", "new_room", asdict(active.registry.rooms.by_id["living"]))
                    ],
                },
                active,
            )
    finally:
        await runtime.aclose()


def test_rename_stages_successor_with_stable_room_and_empty_impact():
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    payload = asdict(room)
    change_set = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [
            successor_edit("room", "living", room, "replace", {**payload, "display_name": "Lounge"})
        ],
    }
    decoded = decode_successor_change_set(change_set, base)
    assert decoded.generation_id == "layer2-" + fingerprint_change_set(change_set)
    assert decoded.changes == (
        {
            "owner_layer": "layer2",
            "object_kind": "room",
            "object_id": "living",
            "operation": "replace",
            "fields": [{"field_path": "/display_name", "old": "Living", "new": "Lounge"}],
        },
    )
    with pytest.raises(ValueError, match="absent from the session"):
        decode_successor_change_set(change_set, base, target_edit={"object_id": "other"})
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        stored_layer5=base.records[3],
        base_composed_generation_id=change_set["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )
    assert candidate.registry.rooms.by_id["living"].display_name == "Lounge"
    assert candidate.impact.base_composed_generation_id == change_set["base_composed_generation_id"]
    assert candidate.impact.entries == ()
    assert candidate.records[3].ref == base.records[3].ref
    with pytest.raises(ValueError, match="manifest differs"):
        stage_change_set_preview(
            stage_decoded_change_set(decoded),
            stored_layer5=base.records[3],
            manifest=replace(candidate.producers.manifest, impact_fingerprint="stale"),
            labels=reaction_descriptor_labels(),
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
                "edits": [{**request["edits"][0], "object_kind": "zone_role_binding"}],
            },
            "kind",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "operation": "add"}],
            },
            "derived",
        ),
        (
            lambda request: {
                **request,
                "edits": [{**request["edits"][0], "payload": None}],
            },
            "invalid field",
        ),
    ],
)
def test_successor_rejects_malformed_or_unsupported_edits(change, error):
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    payload = asdict(room)
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [successor_edit("room", "living", room, "replace", payload)],
    }
    with pytest.raises(ValueError, match=error):
        decode_successor_change_set(change(request), base)


def test_successor_requires_canonical_unique_edits_and_null_remove_payload():
    base, _ = successor_base()
    room = base.registry.rooms.by_id["living"]
    payload = asdict(room)
    edit = successor_edit("room", "living", room, "replace", payload)
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit, edit],
    }
    with pytest.raises(ValueError, match="canonical unique"):
        decode_successor_change_set(request, base)
    sensor = base.registry.sensors.by_id["motion"]
    request["edits"] = [successor_edit("sensor", "motion", sensor, "remove", payload)]
    with pytest.raises(ValueError, match="null payload"):
        decode_successor_change_set(request, base)
    request["edits"] = [successor_edit("sensor", "motion", sensor, "replace", None)]
    _assert_failure(base, request["edits"][0], "invalid_type", None)


def test_unreferenced_sensor_fusion_removal_keeps_derived_room():
    base, _original = successor_base()
    edits = [
        successor_edit(
            "fusion_rule",
            "living_motion_copy",
            base.registry.fusions.by_id["living_motion_copy"],
            "remove",
            None,
        ),
        successor_edit("sensor", "motion", base.registry.sensors.by_id["motion"], "remove", None),
        successor_edit(
            "sensor", "illuminance", base.registry.sensors.by_id["illuminance"], "remove", None
        ),
    ]
    edits.sort(key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"]))
    change_set = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": edits,
    }
    decoded = decode_successor_change_set(change_set, base)
    assert len(decoded.changes) == 3
    assert all(change["operation"] == "remove" for change in decoded.changes)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        stored_layer5=base.records[3],
        base_composed_generation_id=change_set["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )
    assert candidate.registry.rooms.room_ids == frozenset({"living"})
    assert {(claim.fact_type, claim.where.scope) for claim in candidate.semantic.state_claims} == {
        ("occupancy", "casa")
    }
    assert candidate.impact.entries == ()


@pytest.mark.asyncio
async def test_successor_commit_is_durable_and_exact_base_is_fenced(tmp_path):
    path = tmp_path / "successor.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        first, original = successor_base()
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
        payload = asdict(room)
        change_set = {
            "base_composed_generation_id": initial.composed_generation_id,
            "edits": [
                successor_edit(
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
            stage_decoded_change_set(decoded),
            stored_layer5=active.records[3],
            base_composed_generation_id=initial.composed_generation_id,
            labels=reaction_descriptor_labels(),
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
            await restage_first_start_composition(
                SimpleNamespace(states=sample_states()), restarted
            )
        assert restarted.active_composition.registry.rooms.by_id["living"].display_name == "Lounge"
        assert (
            restarted.active_composition.producers.manifest.previous_composed_generation_id
            == initial.composed_generation_id
        )
    finally:
        await restarted.aclose()


async def _rename_after_first_start(runtime):
    first, _ = successor_base()
    initial = await runtime.commit_first_start(
        first,
        actor_ref="admin",
        operation_id="first-start",
        change_set_fingerprint="initial-request",
        reviewed_fingerprint=first.impact.fingerprint,
    )
    active = runtime.active_composition
    room = active.registry.rooms.by_id["living"]
    payload = asdict(room)
    change_set = {
        "base_composed_generation_id": initial.composed_generation_id,
        "edits": [
            successor_edit("room", "living", room, "replace", {**payload, "display_name": "Lounge"})
        ],
    }
    decoded = decode_successor_change_set(change_set, active)
    candidate = stage_change_set_preview(
        stage_decoded_change_set(decoded),
        stored_layer5=active.records[3],
        base_composed_generation_id=initial.composed_generation_id,
        labels=reaction_descriptor_labels(),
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
        assert wait_calls() == 3
        manifest = runtime.active_composition.producers.manifest
        assert manifest.previous_composed_generation_id == initial.composed_generation_id
        assert runtime.active_composition.registry.rooms.by_id["living"].display_name == "Lounge"
        assert (
            runtime.replay_successor(
                "rename-cancelled",
                "rename-request",
                "admin",
                candidate.impact.fingerprint,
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
        outcomes = []
        runtime.writer_host.listen_outcome(outcomes.append)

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
        assert outcomes[-1].kind == "composed_generation" and not outcomes[-1].retained
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S15")
@pytest.mark.asyncio
async def test_failed_successor_write_is_not_retained_and_later_admin_commit_succeeds(
    tmp_path, monkeypatch
):
    runtime = await start_ha_runtime(tmp_path / "successor-not-retained.sqlite3")
    try:
        initial, candidate = await _rename_after_first_start(runtime)
        outcomes = []
        runtime.writer_host.listen_outcome(outcomes.append)
        original = ConfirmedComposedGenerationWrite.__call__

        def failing_write(self, connection):
            raise RuntimeError("injected successor write failure")

        monkeypatch.setattr(ConfirmedComposedGenerationWrite, "__call__", failing_write)
        with pytest.raises(RuntimeError, match="successor composed generation commit failed"):
            await runtime.commit_successor(
                candidate,
                base_composed_generation_id=initial.composed_generation_id,
                actor_ref="admin",
                operation_id="failed-admin",
                change_set_fingerprint="rename-request",
                reviewed_fingerprint=candidate.impact.fingerprint,
            )
        assert outcomes[-1].kind == "composed_generation" and not outcomes[-1].retained
        monkeypatch.setattr(ConfirmedComposedGenerationWrite, "__call__", original)
        committed = await runtime.commit_successor(
            candidate,
            base_composed_generation_id=initial.composed_generation_id,
            actor_ref="admin",
            operation_id="later-admin",
            change_set_fingerprint="rename-request",
            reviewed_fingerprint=candidate.impact.fingerprint,
        )
        assert committed.previous_composed_generation_id == initial.composed_generation_id
    finally:
        await runtime.aclose()


@pytest.mark.spec("CA4-254/S15")
@pytest.mark.asyncio
@pytest.mark.parametrize("cancelled", [False, True])
async def test_failed_first_start_write_releases_command(tmp_path, monkeypatch, cancelled):
    runtime = await start_ha_runtime(tmp_path / "first-start-not-retained.sqlite3")
    try:
        source = routine_change_set()
        first = stage_routine(source)
        outcomes = []
        runtime.writer_host.listen_outcome(outcomes.append)
        original = ConfirmedComposedGenerationWrite.__call__

        def failing_write(self, connection):
            raise RuntimeError("injected first-start write failure")

        monkeypatch.setattr(ConfirmedComposedGenerationWrite, "__call__", failing_write)
        if cancelled:
            _cancel_first_wait(runtime, monkeypatch)
        with pytest.raises(asyncio.CancelledError if cancelled else RuntimeError):
            await runtime.commit_first_start(
                first,
                actor_ref="admin",
                operation_id="failed-first",
                change_set_fingerprint=fingerprint_change_set(source),
                reviewed_fingerprint=first.impact.fingerprint,
            )
        assert outcomes[-1].kind == "composed_generation" and not outcomes[-1].retained
        monkeypatch.setattr(ConfirmedComposedGenerationWrite, "__call__", original)
        committed = await runtime.commit_first_start(
            first,
            actor_ref="admin",
            operation_id="later-first",
            change_set_fingerprint=fingerprint_change_set(source),
            reviewed_fingerprint=first.impact.fingerprint,
        )
        assert committed.previous_composed_generation_id is None
    finally:
        await runtime.aclose()


def test_guard_profile_restage_detects_drift_but_allows_replacement():
    from custom_components.heima.v3.runtime import routine_reaction_staging as staging
    from custom_components.heima.v3.storage.sqlite_composed_generation import (
        stage_layer_record,
    )

    source = routine_change_set()
    base = stage_routine(source)
    profile = json.loads(base.records[3].definition_bytes)["guard_profiles"][0]
    original_stage = staging.stage_routine_reactions

    def drifted(*args, **kwargs):
        result = original_stage(*args, **kwargs)
        archive = json.loads(result.record.definition_bytes)
        archive["guard_profiles"][0]["definition"]["subject"]["room_id"] = "drifted"
        return replace(result, record=stage_layer_record(result.record.ref, archive))

    with patch.object(staging, "stage_routine_reactions", side_effect=drifted):
        with pytest.raises(
            StagingFailure,
            match="Stored Layer-5 Reaction differs from current core staging",
        ):
            staging.restage_routine_reactions(
                base.records[3],
                base.registry,
                base.semantic,
                reaction_descriptor_labels(),
                (),
                frozenset(),
                frozenset(),
                frozenset(),
            )
        edit = {
            "owner_layer": "layer5",
            "object_kind": "guard_profile",
            "object_id": profile["guard_profile_id"],
            "operation": "replace",
            "expected_fingerprint": object_definition_fingerprint("guard_profile", profile),
            "payload": encode_layer5_definition("guard_profile", profile),
        }
        staging.restage_routine_reactions(
            base.records[3],
            base.registry,
            base.semantic,
            reaction_descriptor_labels(),
            (edit,),
            frozenset(),
            frozenset(),
            frozenset(),
        )
