"""One first-install edit set stages cross-referenced Layer-2 declarations."""

import copy
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.contracts.generations import LayerGenerationRef
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ChannelObservationSnapshot,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
)
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview as _stage_first_start_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.light_state_translation import (
    compiled_light_variant,
    light_safe_direction,
    translate_light_state,
)
from custom_components.heima.v3.runtime.routine_apply import prepare_routine_step
from custom_components.heima.v3.runtime.routine_decision import load_routine_plans
from custom_components.heima.v3.runtime.routine_reaction_staging import (
    restage_routine_reactions,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.storage.read_composed_generation import (
    StoredLayerDefinition,
)

_HOME_COMPILED_MEMBER_KEYS = {
    "delay_permission_id",
    "expected_channel_state",
    "member",
    "target",
    "target_contract_id",
    "targeted_facets",
}


def stage_first_start_preview(*args, **kwargs):
    return _stage_first_start_preview(*args, labels=reaction_descriptor_labels(), **kwargs)


def stage_first_start_change_set(change_set, *, area_names, states):
    decoded = decode_change_set(change_set)
    area_registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            areas={key: SimpleNamespace(name=name) for key, name in area_names.items()}
        )
    )
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=states),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    return stage_change_set(decoded, snapshot)


def _edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def _change_set():
    return {
        "base_composed_generation_id": None,
        "edits": [
            _edit(
                "actuator",
                "lamp",
                {
                    "actuator_id": "lamp",
                    "entity_id": "light.lamp",
                    "where": {
                        "scope": "room",
                        "room_id": "living",
                        "zone_id": None,
                        "room_ids": None,
                    },
                    "opening_id": None,
                    "is_external": None,
                    "display_name": None,
                    "actuator_role": None,
                    "channels": [
                        {
                            "controlled_channel": "on_off",
                            "channel_kind": "light",
                            "observable_state_contract_id": "light_state_v1",
                            "actuation_adapter_id": "ha_light_v1",
                            "hold_scope": "channel",
                        }
                    ],
                    "device_id": None,
                    "hold_duration": None,
                    "power_recovery_policy": "never",
                },
            ),
            _edit(
                "opening",
                "window",
                {
                    "opening_id": "window",
                    "room_id": "living",
                    "type": "window",
                    "orientation": "east",
                    "other_side": "outside",
                    "display_name": None,
                },
            ),
            _edit(
                "room",
                "living",
                {
                    "room_id": "living",
                    "ha_area_id": None,
                    "display_name": "Living",
                    "floor": 0,
                    "enclosure": "interior",
                },
            ),
            _edit(
                "sensor",
                "motion",
                {
                    "sensor_id": "motion",
                    "binding": {
                        "kind": "state_read_binding",
                        "entity_id": "binary_sensor.motion",
                        "source": "state",
                    },
                    "where": {
                        "scope": "room",
                        "room_id": "living",
                        "zone_id": None,
                        "room_ids": None,
                    },
                    "fact_type": "occupancy.evidence.motion.motion",
                    "interpretation": {
                        "kind": "mapping_interpretation",
                        "mapping": {"on": True, "off": False},
                        "default": False,
                    },
                    "device_id": None,
                    "related_opening_id": None,
                    "unit": None,
                    "unit_contract": None,
                    "max_source_age": None,
                    "numeric_bounds": None,
                    "expected_device_class": None,
                    "expected_state_class": None,
                    "reliability": 1.0,
                    "physical_evidence_admission": "immediate",
                    "physical_evidence_vacancy": "required",
                    "correlation_group": "pir-living",
                    "recovery_observation": "observed",
                    "display_name": None,
                },
            ),
        ],
    }


def _physical_room_change_set():
    return _change_set()


def _physical_room_and_casa_change_set():
    change_set = _physical_room_change_set()
    casa_sensor = _edit(
        "sensor",
        "casa_motion",
        {
            "sensor_id": "casa_motion",
            "binding": {
                "kind": "state_read_binding",
                "entity_id": "binary_sensor.casa_motion",
                "source": "state",
            },
            "where": {
                "scope": "casa",
                "room_id": None,
                "zone_id": None,
                "room_ids": None,
            },
            "fact_type": "occupancy.evidence.motion.casa_motion",
            "interpretation": {
                "kind": "mapping_interpretation",
                "mapping": {"on": True, "off": False},
                "default": False,
            },
            "device_id": None,
            "related_opening_id": None,
            "unit": None,
            "unit_contract": None,
            "max_source_age": None,
            "numeric_bounds": None,
            "expected_device_class": None,
            "expected_state_class": None,
            "reliability": 1.0,
            "physical_evidence_admission": "immediate",
            "physical_evidence_vacancy": "required",
            "correlation_group": "pir-casa",
            "recovery_observation": "observed",
            "display_name": None,
        },
    )
    change_set["edits"].append(casa_sensor)
    change_set["edits"].sort(key=lambda item: (item["object_kind"], item["object_id"]))
    return change_set


def test_room_and_casa_have_independent_semantic_claims():
    preview = stage_first_start_preview(
        stage_first_start_change_set(
            _physical_room_and_casa_change_set(), area_names={}, states=_states()
        )
    )
    assert {(claim.fact_type, claim.where.scope) for claim in preview.semantic.state_claims} == {
        ("occupancy", "room"),
        ("occupancy", "casa"),
    }
    assert {item.definition.resolver_kind_id for item in preview.semantic.resolved_definitions} == {
        "room_occupancy",
        "casa_occupancy",
    }


def test_physical_room_fusion_stages_exact_semantic_claim():
    candidate = stage_first_start_change_set(
        _physical_room_change_set(), area_names={}, states=_states()
    )
    preview = stage_first_start_preview(candidate)
    claims = {(claim.fact_type, claim.where.scope) for claim in preview.semantic.state_claims}
    assert claims == {("occupancy", "room"), ("occupancy", "casa")}
    assert {item.definition.resolver_id for item in preview.semantic.resolved_definitions} == {
        "room_occupancy:living",
        "casa_occupancy:casa",
    }


def test_physical_room_fusion_rejects_missing_sensor_input():
    change_set = _physical_room_change_set()
    change_set["edits"] = [item for item in change_set["edits"] if item["object_kind"] != "sensor"]
    candidate = stage_first_start_change_set(change_set, area_names={}, states=_states())
    assert "room_occupancy.living" not in candidate.fusions.by_id


def _states():
    lamp = SimpleNamespace(
        state="off",
        attributes={"friendly_name": "Lamp"},
        last_changed=datetime(2026, 1, 1, tzinfo=UTC),
    )
    motion = SimpleNamespace(state="off", attributes={})
    items = {
        "light.lamp": lamp,
        "binary_sensor.motion": motion,
        "binary_sensor.casa_motion": SimpleNamespace(state="off", attributes={}),
        "sensor.illuminance": SimpleNamespace(state="10", attributes={"unit_of_measurement": "lx"}),
    }
    return SimpleNamespace(get=items.get)


def test_full_first_start_set_stages_room_motion_and_light_together():
    candidate = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    assert candidate.rooms.room_ids == frozenset({"living"})
    assert candidate.topology.by_opening_id["window"].room_id == "living"
    assert candidate.sensors.by_id["motion"].fact_type == "occupancy.evidence.motion.motion"
    assert candidate.actuators.by_id["lamp"].entity_id == "light.lamp"
    assert len(candidate.definition_fingerprint) == 64


def test_initial_core_catalog_has_light_and_switch_rows_and_legacy_binding_rejects():
    assert tuple(binding.key for binding in INITIAL_CORE_CHANNEL_BINDINGS) == (
        ("light", "light_state_v1", "ha_light_v1"),
        ("light", "light_state_v1", "ha_switch_v1"),
    )
    assert INITIAL_CORE_CHANNEL_BINDINGS[0].ha_domains == frozenset({"light"})
    assert INITIAL_CORE_CHANNEL_BINDINGS[1].ha_domains == frozenset({"switch"})
    old = _change_set()
    old_channel = old["edits"][0]["payload"]["channels"][0]
    old_channel.update(
        channel_kind="binary",
        observable_state_contract_id="binary_state_v1",
        actuation_adapter_id="ha_binary_v1",
    )
    with pytest.raises(ValueError, match="compatible core binding"):
        stage_first_start_change_set(old, area_names={}, states=_states())


def test_missing_light_and_stale_first_start_base_reject():
    change_set = _change_set()
    with pytest.raises(ValueError, match="absent from staging snapshot"):
        stage_first_start_change_set(
            change_set, area_names={}, states=SimpleNamespace(get=lambda _id: None)
        )
    change_set["base_composed_generation_id"] = "old"
    with pytest.raises(ValueError, match="base must be null"):
        stage_first_start_change_set(change_set, area_names={}, states=_states())


def test_complete_preview_stages_five_layers_and_exact_producer_claims():
    registry = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    preview = stage_first_start_preview(registry)
    assert tuple(record.ref.layer for record in preview.records) == (
        "layer2",
        "layer3",
        "layer4",
        "layer5",
        "layer6",
    )
    assert preview.impact.base_composed_generation_id is None
    assert preview.impact.entries == ()
    assert preview.producers.manifest.layers == tuple(record.ref for record in preview.records)
    assert len(preview.producers.composition.state_claims) == 9


def _routine_change_set(*, member_count=1, power=False, maximum=None):
    change_set = _physical_room_and_casa_change_set()
    actuator = next(item for item in change_set["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["hold_duration"] = {"seconds": 1800}
    subject = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}
    change_set["edits"].extend(
        (
            {
                **_edit(
                    "guard_profile",
                    "living_occupancy",
                    {
                        "subject": subject,
                        "bindings": [
                            {
                                "capability_id": "occupancy",
                                "version": "1",
                                "fact_type": "occupancy",
                                "where": {
                                    "scope": "casa",
                                    "room_id": None,
                                    "zone_id": None,
                                    "room_ids": None,
                                },
                            }
                        ],
                    },
                ),
                "owner_layer": "layer5",
            },
            {
                **_edit(
                    "reaction",
                    "living_lights",
                    {
                        "reaction_descriptor_id": "routine.actuation_bundle",
                        "reaction_descriptor_version": "1",
                        "subject": subject,
                        "trigger": {
                            "kind": "state_transition",
                            "fact_type": "occupancy",
                            "where": subject,
                            "from_value": "present" if maximum is not None else "absent",
                            "to_value": "absent" if maximum is not None else "present",
                        },
                        "canonical_envelope": {
                            "axes": [],
                            "supported_cells": [
                                {"axis_values": [], "support": None, "calibrated": None}
                            ],
                        },
                        "bundle": [
                            {
                                "actuator_id": "lamp",
                                "controlled_channel": "on_off",
                                "action_intent": "light_state",
                                "parameters": {"power": power},
                            }
                            for _ in range(member_count)
                        ],
                        "guard_profile_id": "living_occupancy",
                        "timing_path_id": "room_vacancy_return_delay"
                        if maximum is not None
                        else None,
                        "maximum_delay_seconds": maximum,
                        **(
                            {"minimum_delay_seconds": 60, "seed_delay_seconds": 60}
                            if maximum is not None
                            else {}
                        ),
                    },
                ),
                "owner_layer": "layer5",
            },
        )
    )
    change_set["edits"].sort(
        key=lambda item: (item["owner_layer"], item["object_kind"], item["object_id"])
    )
    for edit in change_set["edits"]:
        if edit["object_kind"] == "guard_profile":
            profile = edit["payload"]
            edit["payload"] = {
                "guard_profile_id": edit["object_id"],
                "subject": profile["subject"],
                "bindings": [
                    {
                        "capability": {key: binding[key] for key in ("capability_id", "version")},
                        "canonical_binding": {key: binding[key] for key in ("fact_type", "where")},
                    }
                    for binding in profile["bindings"]
                ],
            }
        elif edit["object_kind"] == "reaction":
            config = edit["payload"]
            edit["payload"] = {
                "reaction_id": edit["object_id"],
                "reaction_descriptor_id": config.pop("reaction_descriptor_id"),
                "reaction_descriptor_version": config.pop("reaction_descriptor_version"),
                "relation_profile": None,
                "subject": config.pop("subject"),
                "canonical_descriptor_configuration": config,
                "display_name": None,
                "group_label": None,
            }
    return change_set


def _stage_routine(change_set):
    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(change_set, area_names={}, states=_states())
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


@pytest.mark.spec("CA4-193/S11")
def test_guard_profile_flat_binding_is_rejected_at_its_definition_path():
    request = _routine_change_set()
    edit = _routine_edit(request, "guard_profile")
    edit["payload"]["bindings"][0] = {
        "capability_id": "occupancy",
        "version": "1",
        "fact_type": "occupancy",
        "where": {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None},
    }
    _assert_staging_failure(
        lambda: _stage_routine(request),
        "required",
        "/bindings/0/canonical_binding",
        {},
        ("layer5", "guard_profile", edit["object_id"]),
    )


@pytest.mark.spec("CA4-193/S13")
@pytest.mark.parametrize(
    "kind,field",
    [
        ("guard_profile", "definition_fingerprint"),
        ("guard_profile", "generation_index"),
        ("reaction", "evaluation_plan"),
        ("reaction", "staged_by"),
    ],
)
def test_layer5_definition_rejects_staging_assigned_fields(kind, field):
    request = _routine_change_set()
    edit = _routine_edit(request, kind)
    edit["payload"][field] = "not administrator-authored"
    _assert_staging_failure(
        lambda: _stage_routine(request),
        "invalid_value",
        "/" + field,
        {},
        ("layer5", kind, edit["object_id"]),
    )


def test_routine_bundle_eight_members_stages_and_nine_rejects():
    preview = _stage_routine(_routine_change_set(member_count=8))
    assert preview.records[3].ref.layer == "layer5"
    assert (
        preview.records[3].ref.definition_fingerprint
        != stage_first_start_preview(preview.registry).records[3].ref.definition_fingerprint
    )
    with pytest.raises(ValueError, match="one and eight"):
        _stage_routine(_routine_change_set(member_count=9))


def test_routine_light_translation_and_delay_permission_are_exact():
    preview = _stage_routine(_routine_change_set(maximum=3600))
    definition = json.loads(preview.records[3].definition_bytes)["definitions"][0]
    member = definition["compiled_bundle"][0]
    assert set(member) == _HOME_COMPILED_MEMBER_KEYS
    assert member["target"] == {"power": False}
    assert translate_light_state("light_state", "light", "ha_light_v1", False).service == (
        "light.turn_off"
    )
    assert translate_light_state("light_state", "light", "ha_light_v1", True).service == (
        "light.turn_on"
    )
    assert member["delay_permission_id"] == "light_state.power_off.room_vacancy_return_delay.v1"
    stored = StoredLayerDefinition(preview.records[3].ref, preview.records[3].definition_bytes)
    assert (
        restage_routine_reactions(
            stored,
            preview.registry,
            preview.semantic,
            reaction_descriptor_labels(),
            (),
            frozenset(),
            frozenset(),
            frozenset(),
        ).record.definition_bytes
        == stored.definition_bytes
    )
    with pytest.raises(ValueError, match="core permission"):
        _stage_routine(_routine_change_set(maximum=3601))
    with pytest.raises(ValueError, match="power off"):
        _stage_routine(_routine_change_set(power=True, maximum=1200))


@pytest.mark.spec("CA4-197/S3")
def test_pre_adapter_routine_archive_restages_unchanged():
    """The 12c7a55d synthetic archive carries the six pre-CA4-197a member keys."""
    encoded = (Path(__file__).parents[2] / "data/ca4_197a_pre_adapter_layer5.json").read_bytes()
    digest = sha256(encoded).hexdigest()
    stored = StoredLayerDefinition(
        LayerGenerationRef("layer5", f"layer5-{digest}", digest), encoded
    )
    preview = _stage_routine(_routine_change_set())
    member = json.loads(encoded)["definitions"][0]["compiled_bundle"][0]
    assert set(member) == _HOME_COMPILED_MEMBER_KEYS
    restaged = restage_routine_reactions(
        stored,
        preview.registry,
        preview.semantic,
        reaction_descriptor_labels(),
        (),
        frozenset(),
        frozenset(),
        frozenset(),
    )
    assert restaged.record.ref == stored.ref
    assert restaged.record.definition_bytes == stored.definition_bytes


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("minimum_delay_seconds", 59, "60s minimum"),
        ("seed_delay_seconds", 59, "within its bounds"),
        ("seed_delay_seconds", 120, "within its bounds"),
        ("maximum_delay_seconds", 60.0001, "whole milliseconds"),
        ("seed_delay_seconds", True, "seed needs a number"),
    ],
)
def test_vacancy_delay_rejects_invalid_window(field, value, message):
    change_set = _routine_change_set(maximum=60)
    reaction = next(item for item in change_set["edits"] if item["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"][field] = value
    with pytest.raises(ValueError, match=message):
        _stage_routine(change_set)


def test_routine_rejects_wrong_target_and_adapter():
    target = _routine_change_set()
    reaction = next(item for item in target["edits"] if item["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["bundle"][0]["parameters"] = {
        "brightness": 0.5
    }
    with pytest.raises(ValueError, match="Light target"):
        _stage_routine(target)
    adapter = _routine_change_set()
    actuator = next(item for item in adapter["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["channels"][0]["actuation_adapter_id"] = "other"
    with pytest.raises(ValueError, match="compatible core binding"):
        _stage_routine(adapter)


def _isolated_routine(*, maximum=None, member_count=1):
    request = _routine_change_set(maximum=maximum, member_count=member_count)
    for edit in request["edits"]:
        if edit["object_kind"] in ("guard_profile", "reaction"):
            edit["payload"] = copy.deepcopy(edit["payload"])
            if edit["object_kind"] == "reaction":
                edit["payload"]["canonical_descriptor_configuration"]["trigger"]["where"] = (
                    copy.deepcopy(
                        edit["payload"]["canonical_descriptor_configuration"]["trigger"]["where"]
                    )
                )
    return request


def _routine_edit(request, kind):
    return next(edit for edit in request["edits"] if edit["object_kind"] == kind)


def _replace_pointer(payload, pointer, value):
    if "canonical_descriptor_configuration" in payload:
        head = pointer.split("/")[1]
        if head not in {
            "reaction_id",
            "reaction_descriptor_id",
            "reaction_descriptor_version",
            "relation_profile",
            "subject",
            "display_name",
            "group_label",
            "canonical_descriptor_configuration",
        }:
            pointer = "/canonical_descriptor_configuration" + pointer
    elif "guard_profile_id" in payload and pointer.startswith("/bindings/"):
        parts = pointer.split("/")
        if len(parts) > 3 and parts[3] not in ("capability", "canonical_binding"):
            parts.insert(
                3,
                "capability" if parts[3] in ("capability_id", "version") else "canonical_binding",
            )
            pointer = "/".join(parts)
    parts = pointer.strip("/").split("/")
    parent = payload
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = int(parts[-1]) if isinstance(parent, list) else parts[-1]
    if value is _DELETE:
        parent.pop(key)
    else:
        parent[key] = value


_DELETE = object()


def _assert_staging_failure(action, code, path, params, identity):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    if identity[1] == "reaction" and path is not None:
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
    elif identity[1] == "guard_profile" and path is not None and path.startswith("/bindings/"):
        parts = path.split("/")
        if len(parts) > 3 and parts[3] not in ("capability", "canonical_binding"):
            parts.insert(
                3,
                "capability" if parts[3] in ("capability_id", "version") else "canonical_binding",
            )
            path = "/".join(parts)
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == (code, path, params, *identity)


@pytest.mark.parametrize(
    ("kind", "maximum", "pointer", "value", "code", "path", "params"),
    [
        (
            "guard_profile",
            None,
            "/subject/room_id",
            "missing",
            "unknown_reference",
            "/subject/room_id",
            {"reference_kind": "room"},
        ),
        (
            "guard_profile",
            None,
            "/subject/scope",
            "casa",
            "invalid_value",
            "/subject/scope",
            {},
        ),
        ("reaction", None, "/reaction_descriptor_id", "other", "unsupported", None, {}),
        (
            "reaction",
            None,
            "/guard_profile_id",
            "missing",
            "unknown_reference",
            "/guard_profile_id",
            {"reference_kind": "guard_profile"},
        ),
        (
            "reaction",
            None,
            "/guard_profile_id",
            7,
            "invalid_type",
            "/guard_profile_id",
            {},
        ),
        (
            "reaction",
            None,
            "/canonical_envelope",
            {},
            "invalid_value",
            "/canonical_envelope",
            {},
        ),
        (
            "reaction",
            None,
            "/trigger/kind",
            "other",
            "invalid_value",
            "/trigger/kind",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle",
            [],
            "out_of_range",
            "/bundle",
            {"min": 1, "max": 8},
        ),
        ("reaction", None, "/bundle", 7, "invalid_type", "/bundle", {}),
        (
            "reaction",
            None,
            "/bundle/0/actuator_id",
            "missing",
            "unknown_reference",
            "/bundle/0/actuator_id",
            {"reference_kind": "actuator"},
        ),
        (
            "reaction",
            None,
            "/bundle/0/controlled_channel",
            "missing",
            "unknown_reference",
            "/bundle/0/controlled_channel",
            {"reference_kind": "channel"},
        ),
        (
            "reaction",
            None,
            "/bundle/0/parameters/power",
            7,
            "invalid_type",
            "/bundle/0/parameters/power",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/action_intent",
            "other",
            "unsupported",
            "/bundle/0",
            {},
        ),
        (
            "reaction",
            60,
            "/minimum_delay_seconds",
            59,
            "out_of_range",
            "/minimum_delay_seconds",
            {"min": 60},
        ),
        (
            "reaction",
            60,
            "/seed_delay_seconds",
            61,
            "out_of_range",
            "/seed_delay_seconds",
            {},
        ),
        (
            "reaction",
            60,
            "/maximum_delay_seconds",
            3601,
            "out_of_range",
            "/maximum_delay_seconds",
            {"min": 0, "max": 3600},
        ),
        (
            "reaction",
            60,
            "/maximum_delay_seconds",
            60.0001,
            "invalid_value",
            "/maximum_delay_seconds",
            {},
        ),
        (
            "reaction",
            60,
            "/seed_delay_seconds",
            True,
            "invalid_type",
            "/seed_delay_seconds",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/parameters/power",
            _DELETE,
            "required",
            "/bundle/0/parameters/power",
            {},
        ),
        ("guard_profile", None, "/subject", [], "invalid_type", "/subject", {}),
        (
            "guard_profile",
            None,
            "/subject/scope",
            7,
            "invalid_type",
            "/subject/scope",
            {},
        ),
        (
            "guard_profile",
            None,
            "/subject/room_id",
            7,
            "invalid_type",
            "/subject/room_id",
            {},
        ),
        (
            "guard_profile",
            None,
            "/subject/room_id",
            "",
            "invalid_value",
            "/subject/room_id",
            {},
        ),
        ("guard_profile", None, "/bindings", _DELETE, "required", "/bindings", {}),
        (
            "reaction",
            None,
            "/reaction_descriptor_version",
            "other",
            "unsupported",
            None,
            {},
        ),
        (
            "reaction",
            None,
            "/subject/room_id",
            "missing",
            "unknown_reference",
            "/subject/room_id",
            {"reference_kind": "room"},
        ),
        ("reaction", None, "/trigger", [], "invalid_type", "/trigger", {}),
        (
            "reaction",
            None,
            "/trigger/fact_type",
            "other",
            "invalid_value",
            "/trigger/fact_type",
            {},
        ),
        ("reaction", None, "/trigger/where", [], "invalid_type", "/trigger/where", {}),
        (
            "reaction",
            None,
            "/trigger/where/scope",
            "casa",
            "invalid_value",
            "/trigger/where/scope",
            {},
        ),
        (
            "reaction",
            None,
            "/trigger/from_value",
            "other",
            "invalid_value",
            "/trigger",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle",
            [{}] * 9,
            "out_of_range",
            "/bundle",
            {"min": 1, "max": 8},
        ),
        (
            "reaction",
            None,
            "/maximum_delay_seconds",
            60,
            "invalid_value",
            "/maximum_delay_seconds",
            {},
        ),
        ("reaction", 60, "/timing_path_id", [], "invalid_type", "/timing_path_id", {}),
        (
            "reaction",
            60,
            "/minimum_delay_seconds",
            True,
            "invalid_type",
            "/minimum_delay_seconds",
            {},
        ),
        (
            "reaction",
            60,
            "/maximum_delay_seconds",
            True,
            "invalid_type",
            "/maximum_delay_seconds",
            {},
        ),
        (
            "reaction",
            60,
            "/seed_delay_seconds",
            0,
            "out_of_range",
            "/seed_delay_seconds",
            {"min": 0},
        ),
        (
            "reaction",
            60,
            "/minimum_delay_seconds",
            0,
            "out_of_range",
            "/minimum_delay_seconds",
            {"min": 0},
        ),
        (
            "reaction",
            60,
            "/maximum_delay_seconds",
            0,
            "out_of_range",
            "/maximum_delay_seconds",
            {"min": 0},
        ),
        ("reaction", None, "/bundle/0", [], "invalid_type", "/bundle/0", {}),
        (
            "reaction",
            None,
            "/bundle/0/action_intent",
            _DELETE,
            "required",
            "/bundle/0/action_intent",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/actuator_id",
            7,
            "invalid_type",
            "/bundle/0/actuator_id",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/controlled_channel",
            7,
            "invalid_type",
            "/bundle/0/controlled_channel",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/parameters",
            [],
            "invalid_type",
            "/bundle/0/parameters",
            {},
        ),
        (
            "reaction",
            None,
            "/bundle/0/parameters",
            {"power": False, "other": 1},
            "invalid_value",
            "/bundle/0/parameters",
            {},
        ),
        ("reaction", 60, "/bundle/0/parameters/power", True, "unsupported", None, {}),
    ],
)
def test_r2b_routine_error_contract(kind, maximum, pointer, value, code, path, params):
    request = _isolated_routine(maximum=maximum)
    edit = _routine_edit(request, kind)
    _replace_pointer(edit["payload"], pointer, value)
    _assert_staging_failure(
        lambda: _stage_routine(request),
        code,
        path,
        params,
        ("layer5", kind, edit["object_id"]),
    )


@pytest.mark.parametrize(
    ("kind", "value", "code"),
    [
        ("guard_profile", [], "invalid_type"),
        ("guard_profile", {}, "required"),
        ("reaction", [], "invalid_type"),
        ("reaction", {}, "required"),
    ],
)
def test_r2b_whole_payload_controls(kind, value, code):
    request = _isolated_routine()
    edit = _routine_edit(request, kind)
    edit["payload"] = value
    _assert_staging_failure(
        lambda: _stage_routine(request),
        code,
        "/bindings"
        if value == {} and kind == "guard_profile"
        else "/canonical_descriptor_configuration"
        if value == {}
        else None,
        {},
        ("layer5", kind, edit["object_id"]),
    )


def test_r2b_member_index_pointer():
    request = _isolated_routine(member_count=2)
    edit = _routine_edit(request, "reaction")
    edit["payload"]["canonical_descriptor_configuration"]["bundle"][1]["actuator_id"] = "missing"
    _assert_staging_failure(
        lambda: _stage_routine(request),
        "unknown_reference",
        "/bundle/1/actuator_id",
        {"reference_kind": "actuator"},
        ("layer5", "reaction", edit["object_id"]),
    )


@pytest.mark.parametrize(
    ("pointer", "value", "code", "path"),
    [
        ("/timing_path_id", "other", "unsupported", "/timing_path_id"),
        (
            "/bundle",
            [
                {
                    "actuator_id": "lamp",
                    "controlled_channel": "on_off",
                    "action_intent": "light_state",
                    "parameters": {"power": False},
                }
            ]
            * 2,
            "invalid_value",
            "/bundle",
        ),
        ("/trigger/from_value", "absent", "invalid_value", "/trigger"),
        ("/maximum_delay_seconds", "bad", "invalid_type", "/maximum_delay_seconds"),
    ],
)
def test_r2b_delayed_configuration_conditions_are_independent(pointer, value, code, path):
    request = _isolated_routine(maximum=60)
    edit = _routine_edit(request, "reaction")
    _replace_pointer(edit["payload"], pointer, value)
    _assert_staging_failure(
        lambda: _stage_routine(request),
        code,
        path,
        {},
        ("layer5", "reaction", edit["object_id"]),
    )


@pytest.mark.parametrize(
    ("minimum", "seed", "maximum", "path"),
    [
        (60.0001, 60.001, 61, "/minimum_delay_seconds"),
        (60, 60.0001, 61, "/seed_delay_seconds"),
        (60, 60, 60.0001, "/maximum_delay_seconds"),
    ],
)
def test_r2b_millisecond_controls(minimum, seed, maximum, path):
    request = _isolated_routine(maximum=60)
    payload = _routine_edit(request, "reaction")["payload"]
    config = payload["canonical_descriptor_configuration"]
    config["minimum_delay_seconds"] = minimum
    config["seed_delay_seconds"] = seed
    config["maximum_delay_seconds"] = maximum
    _assert_staging_failure(
        lambda: _stage_routine(request),
        "invalid_value",
        path,
        {},
        ("layer5", "reaction", _routine_edit(request, "reaction")["object_id"]),
    )


def _stage_routine_without_claim(request, where_key):
    from custom_components.heima.v3.runtime.routine_reaction_staging import (
        stage_routine_reactions,
    )

    preview = _stage_routine(request)
    semantic = copy.copy(preview.semantic)
    object.__setattr__(
        semantic,
        "state_claims",
        tuple(claim for claim in semantic.state_claims if claim.where.key != where_key),
    )
    stage_routine_reactions(
        decode_change_set(request).layer5_edits,
        preview.registry,
        semantic,
        reaction_descriptor_labels(),
    )


@pytest.mark.parametrize(
    ("case", "kind", "code", "path", "params"),
    [
        (
            "guard_claim",
            "guard_profile",
            "unknown_reference",
            "/bindings",
            {"reference_kind": "occupancy_claim"},
        ),
        ("profile_subject", "reaction", "conflict", "/guard_profile_id", {}),
        ("trigger_where", "reaction", "conflict", "/trigger/where", {}),
        (
            "trigger_claim",
            "reaction",
            "unknown_reference",
            "/trigger/where",
            {"reference_kind": "occupancy_claim"},
        ),
        ("actuator_hold", "reaction", "invalid_value", "/bundle/0/actuator_id", {}),
    ],
)
def test_r2b_candidate_dependent_controls(case, kind, code, path, params):
    request = _isolated_routine()
    action = None
    if case in ("guard_claim", "trigger_claim"):
        claim_key = ("casa",) if case == "guard_claim" else ("room", "living")

        def stage_without_claim(request):
            _stage_routine_without_claim(request, claim_key)

        action = stage_without_claim
    elif case == "profile_subject":
        room = copy.deepcopy(_routine_edit(request, "room"))
        room["object_id"] = "other"
        room["payload"]["room_id"] = "other"
        room["payload"]["display_name"] = "Other"
        request["edits"].append(room)
        request["edits"].sort(
            key=lambda edit: (
                edit["owner_layer"],
                edit["object_kind"],
                edit["object_id"],
            )
        )
        _routine_edit(request, "guard_profile")["payload"]["subject"]["room_id"] = "other"
    elif case == "trigger_where":
        _routine_edit(request, "reaction")["payload"]["canonical_descriptor_configuration"][
            "trigger"
        ]["where"]["room_id"] = "other"
    else:
        _routine_edit(request, "actuator")["payload"]["hold_duration"] = None
    _assert_staging_failure(
        lambda: (action or _stage_routine)(request),
        code,
        path,
        params,
        ("layer5", kind, _routine_edit(request, kind)["object_id"]),
    )


def _routine_pointers(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _routine_pointers(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _routine_pointers(item, f"{path}/{index}")
    if path:
        yield path


def test_every_r2b_payload_mutation_fails_typed_and_bound():
    tried = 0
    for maximum in (None, 60):
        for kind in ("guard_profile", "reaction"):
            for pointer in _routine_pointers(
                _routine_edit(_isolated_routine(maximum=maximum), kind)["payload"]
            ):
                for value in (_DELETE, None, 7, -1, "", [], {}, True, "x"):
                    request = _isolated_routine(maximum=maximum)
                    edit = _routine_edit(request, kind)
                    _replace_pointer(edit["payload"], pointer, value)
                    tried += 1
                    try:
                        _stage_routine(request)
                    except StagingFailure as failure:
                        assert (
                            failure.owner_layer,
                            failure.object_kind,
                            failure.object_id,
                        ) == (
                            "layer5",
                            kind,
                            edit["object_id"],
                        ), (pointer, value)
                    except Exception as error:  # noqa: BLE001 - report any untyped failure
                        pytest.fail(f"untyped {type(error).__name__} at {pointer}: {error}")
    assert tried > 600


def test_r2b_light_translation_and_permission_errors_are_typed():
    from custom_components.heima.v3.runtime.light_state_translation import (
        light_delay_permission,
        translate_light_state,
    )

    _assert_staging_failure(
        lambda: translate_light_state("other", "light", "ha_light_v1", False),
        "unsupported",
        None,
        {},
        (None, None, None),
    )
    off = translate_light_state("light_state", "light", "ha_light_v1", False)
    on = translate_light_state("light_state", "light", "ha_light_v1", True)
    for translated, path, maximum, code, pointer, params in (
        (off, "other", 60, "unsupported", "/timing_path_id", {}),
        (on, "room_vacancy_return_delay", 60, "unsupported", None, {}),
        (
            off,
            "room_vacancy_return_delay",
            3601,
            "out_of_range",
            "/maximum_delay_seconds",
            {"min": 0, "max": 3600},
        ),
    ):
        _assert_staging_failure(
            lambda translated=translated, path=path, maximum=maximum: light_delay_permission(
                translated, timing_path_id=path, maximum_seconds=maximum
            ),
            code,
            pointer,
            params,
            (None, None, None),
        )


@pytest.mark.parametrize(
    ("case", "code", "params"),
    [
        ("invalid_json", "invalid_value", {}),
        ("noncanonical", "invalid_value", {}),
        ("root_type", "invalid_type", {}),
        ("root_layer", "invalid_value", {}),
        ("definitions_type", "invalid_value", {}),
        ("profiles_type", "invalid_value", {}),
        ("profile_shape", "required", {}),
        ("profile_id", "invalid_type", {}),
        ("reaction_shape", "required", {}),
        ("reaction_type", "invalid_type", {}),
        ("reaction_extra", "invalid_value", {}),
        ("generation_id_type", "invalid_value", {}),
        ("generation_id_empty", "invalid_value", {}),
        ("reaction_id", "invalid_type", {}),
        ("reaction_payload", "unknown_reference", {"reference_kind": "guard_profile"}),
        ("fingerprint", "conflict", {}),
    ],
)
def test_r2b_restaged_archive_failure_has_no_edit_reference(case, code, params):
    import json

    from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
    from custom_components.heima.v3.runtime.routine_reaction_staging import (
        restage_routine_reactions,
    )
    from custom_components.heima.v3.storage.read_composed_generation import (
        StoredLayerDefinition,
    )

    preview = _stage_routine(_routine_change_set())
    archived = json.loads(preview.records[3].definition_bytes)
    if case == "invalid_json":
        data = b"invalid json"
    elif case == "noncanonical":
        data = preview.records[3].definition_bytes + b" "
    else:
        if case == "root_type":
            archived = []
        elif case == "root_layer":
            archived["layer"] = "other"
        elif case == "definitions_type":
            archived["definitions"] = {}
        elif case == "profiles_type":
            archived["guard_profiles"] = {}
        elif case == "profile_shape":
            archived["guard_profiles"][0].pop("definition")
        elif case == "profile_id":
            archived["guard_profiles"][0]["guard_profile_id"] = []
        elif case == "reaction_shape":
            archived["definitions"][0].pop("compiled_bundle")
        elif case == "reaction_type":
            archived["definitions"][0] = []
        elif case == "reaction_extra":
            archived["definitions"][0]["extra"] = True
        elif case == "generation_id_type":
            archived["definitions"][0]["configuration_generation_id"] = []
        elif case == "generation_id_empty":
            archived["definitions"][0]["configuration_generation_id"] = ""
        elif case == "reaction_id":
            archived["definitions"][0]["reaction_id"] = []
        elif case == "reaction_payload":
            archived["definitions"][0]["configuration"]["guard_profile_id"] = "missing"
        else:
            archived["definitions"][0]["plan_fingerprint"] = "wrong"
        data = canonical_json_bytes(archived)
    stored = StoredLayerDefinition(preview.records[3].ref, data)
    _assert_staging_failure(
        lambda: restage_routine_reactions(
            stored,
            preview.registry,
            preview.semantic,
            reaction_descriptor_labels(),
            (),
            frozenset(),
            frozenset(),
            frozenset(),
        ),
        code,
        None,
        params,
        (None, None, None),
    )


def _switch_request(*, power=False, maximum=None):
    request = _routine_change_set(power=power, maximum=maximum)
    actuator = next(item for item in request["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["entity_id"] = "switch.lamp"
    actuator["payload"]["channels"][0]["actuation_adapter_id"] = "ha_switch_v1"
    return request


def _stage_switch(request):
    decoded = decode_change_set(request)
    old_states = _states()
    lamp = old_states.get("light.lamp")
    states = SimpleNamespace(
        get=lambda entity_id: lamp if entity_id == "switch.lamp" else old_states.get(entity_id)
    )
    registry = stage_first_start_change_set(request, area_names={}, states=states)
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


@pytest.mark.spec("CA4-197/S3")
def test_switch_routine_compiles_with_own_delay_and_safe_direction():
    delayed = _stage_switch(_switch_request(maximum=3600))
    compiled = json.loads(delayed.records[3].definition_bytes)["definitions"][0]["compiled_bundle"][
        0
    ]
    assert compiled["target"] == {"power": False}
    assert set(compiled) == _HOME_COMPILED_MEMBER_KEYS
    assert compiled["delay_permission_id"] == (
        "light_state.power_off.room_vacancy_return_delay.switch.v1"
    )
    plan = load_routine_plans(delayed.records[3])[0]
    assert plan.members[0].semantic_variant_id == "safe_direction"
    assert plan.delay_permission_id == compiled["delay_permission_id"]
    assert light_safe_direction(
        translate_light_state("light_state", "light", "ha_switch_v1", False)
    )
    on = _stage_switch(_switch_request(power=True))
    on_compiled = json.loads(on.records[3].definition_bytes)["definitions"][0]["compiled_bundle"][0]
    assert on_compiled["target"] == {"power": True}
    assert translate_light_state("light_state", "light", "ha_switch_v1", True).service == (
        "switch.turn_on"
    )
    assert load_routine_plans(on.records[3])[0].members[0].semantic_variant_id == "default"
    step = prepare_routine_step(
        actuator_id="lamp",
        controlled_channel="on_off",
        entity_id="switch.lamp",
        expected_power=True,
        reaction_id="living_lights",
        configuration_generation_id="generation",
        reaction_activation_id="activation",
        snapshot_id="snapshot",
        hold_duration=Window(1800),
        observation=ChannelObservationSnapshot("epoch", 1, (("power", "false"),)),
        actuation_adapter_id="ha_switch_v1",
    )
    assert step.service == "switch.turn_on"


@pytest.mark.spec("CA4-197/S3")
@pytest.mark.parametrize("adapter", ("light", "switch"))
@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("target_contract_id", "other"),
        ("targeted_facets", ["power", "brightness"]),
        ("target", {"power": True}),
        ("expected_channel_state", {"power": True}),
    ),
)
def test_compiled_power_off_variant_requires_complete_target(adapter, field, value):
    preview = (
        _stage_switch(_switch_request())
        if adapter == "switch"
        else _stage_routine(_routine_change_set())
    )
    compiled = json.loads(preview.records[3].definition_bytes)["definitions"][0]["compiled_bundle"][
        0
    ]
    assert compiled_light_variant(compiled) == "safe_direction"
    assert compiled_light_variant({**compiled, field: value}) == "default"


def test_switch_changed_facets_hold_scope_rejects():
    request = _switch_request()
    actuator = next(item for item in request["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["channels"][0]["hold_scope"] = "changed_facets"
    with pytest.raises(StagingFailure) as caught:
        _stage_switch(request)
    assert (caught.value.code, caught.value.field_path) == (
        "invalid_value",
        "/channels/0/hold_scope",
    )
