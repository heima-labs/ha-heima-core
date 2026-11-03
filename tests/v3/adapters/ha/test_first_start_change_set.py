"""One first-install edit set stages cross-referenced Layer-2 declarations."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.runtime.actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
)
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview as stage_first_start_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)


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
                    "where": {"scope": "room", "room_id": "living"},
                    "channels": [
                        {
                            "controlled_channel": "on_off",
                            "channel_kind": "light",
                            "observable_state_contract_id": "light_state_v1",
                            "actuation_adapter_id": "ha_light_v1",
                            "hold_scope": "channel",
                        }
                    ],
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
                    "entity_id": "binary_sensor.motion",
                    "where": {"scope": "room", "room_id": "living"},
                    "fact_type": "occupancy.evidence.motion.motion",
                    "mapping": {"on": True, "off": False},
                    "default": False,
                    "physical_evidence_admission": "immediate",
                    "correlation_group": "pir-living",
                    "recovery_observation": "observed",
                },
            ),
        ],
    }


def _physical_room_change_set(*, false_dwell=0.04):
    change_set = _change_set()
    fusion = _edit(
        "fusion_rule",
        "living_physical",
        {
            "fusion_id": "living_physical",
            "inputs": [
                {
                    "fact_type": "occupancy.evidence.motion.motion",
                    "where": {"scope": "room", "room_id": "living"},
                }
            ],
            "configuration": {
                "bindings": [
                    {
                        "input_index": 0,
                        "role": "primary",
                        "true_weight": 1.0,
                        "false_weight": 1.0,
                        "required_for_false": True,
                    }
                ],
                "true_threshold": 1.0,
                "false_threshold": 1.0,
            },
            "where": {"scope": "room", "room_id": "living"},
            "stability": {
                "to_true": None,
                "to_false": false_dwell,
                "unavailable_grace": None,
            },
        },
    )
    change_set["edits"].append(fusion)
    change_set["edits"].sort(key=lambda item: (item["object_kind"], item["object_id"]))
    return change_set


def _physical_room_and_casa_change_set(*, false_dwell=0.04):
    change_set = _physical_room_change_set(false_dwell=false_dwell)
    casa_sensor = _edit(
        "sensor",
        "casa_motion",
        {
            "sensor_id": "casa_motion",
            "entity_id": "binary_sensor.casa_motion",
            "where": {"scope": "casa", "room_id": None},
            "fact_type": "occupancy.evidence.motion.casa_motion",
            "mapping": {"on": True, "off": False},
            "default": False,
            "physical_evidence_admission": "immediate",
            "correlation_group": "pir-casa",
            "recovery_observation": "observed",
        },
    )
    casa_fusion = _edit(
        "fusion_rule",
        "casa_physical",
        {
            **next(
                item["payload"]
                for item in change_set["edits"]
                if item["object_id"] == "living_physical"
            ),
            "fusion_id": "casa_physical",
            "inputs": [
                {
                    "fact_type": "occupancy.evidence.motion.casa_motion",
                    "where": {"scope": "casa", "room_id": None},
                }
            ],
            "where": {"scope": "casa", "room_id": None},
        },
    )
    change_set["edits"].extend((casa_sensor, casa_fusion))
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
    assert claims == {("occupancy", "room")}
    assert preview.semantic.resolved_definitions[0].definition.resolver_id == (
        "room_occupancy:living"
    )


def test_physical_room_fusion_rejects_missing_sensor_input():
    change_set = _physical_room_change_set()
    change_set["edits"] = [item for item in change_set["edits"] if item["object_kind"] != "sensor"]
    with pytest.raises(ValueError, match="input|Sensor"):
        stage_first_start_change_set(change_set, area_names={}, states=_states())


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
    }
    return SimpleNamespace(get=items.get)


def test_full_first_start_set_stages_room_motion_and_light_together():
    candidate = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    assert candidate.rooms.room_ids == frozenset({"living"})
    assert candidate.topology.by_opening_id["window"].room_id == "living"
    assert candidate.sensors.by_id["motion"].fact_type == "occupancy.evidence.motion.motion"
    assert candidate.actuators.by_id["lamp"].entity_id == "light.lamp"
    assert len(candidate.definition_fingerprint) == 64


def test_initial_core_catalog_is_one_light_row_and_legacy_binding_rejects():
    assert tuple(binding.key for binding in INITIAL_CORE_CHANNEL_BINDINGS) == (
        ("light", "light_state_v1", "ha_light_v1"),
    )
    assert INITIAL_CORE_CHANNEL_BINDINGS[0].ha_domains == frozenset({"light"})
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
    assert len(preview.producers.composition.state_claims) == 5


def _routine_change_set(*, member_count=1, power=False, maximum=None):
    change_set = _physical_room_and_casa_change_set()
    actuator = next(item for item in change_set["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["hold_duration"] = 1800
    subject = {"scope": "room", "room_id": "living"}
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
                                "where": {"scope": "casa", "room_id": None},
                                "pass_value": "present",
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
    return change_set


def _stage_routine(change_set):
    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(change_set, area_names={}, states=_states())
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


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
    import json

    from custom_components.heima.v3.runtime.light_state_translation import (
        translate_light_state,
    )
    from custom_components.heima.v3.runtime.routine_reaction_staging import (
        restage_routine_reactions,
    )
    from custom_components.heima.v3.storage.read_composed_generation import (
        StoredLayerDefinition,
    )

    preview = _stage_routine(_routine_change_set(maximum=3600))
    definition = json.loads(preview.records[3].definition_bytes)["definitions"][0]
    member = definition["compiled_bundle"][0]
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
            stored, preview.registry, preview.semantic
        ).record.definition_bytes
        == stored.definition_bytes
    )
    with pytest.raises(ValueError, match="core permission"):
        _stage_routine(_routine_change_set(maximum=3601))
    with pytest.raises(ValueError, match="power off"):
        _stage_routine(_routine_change_set(power=True, maximum=1200))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("minimum_delay_seconds", 59, "60s minimum"),
        ("seed_delay_seconds", 59, "within its bounds"),
        ("seed_delay_seconds", 120, "within its bounds"),
        ("maximum_delay_seconds", 60.0001, "whole milliseconds"),
        ("seed_delay_seconds", True, "numeric minimum and seed"),
    ],
)
def test_vacancy_delay_rejects_invalid_window(field, value, message):
    change_set = _routine_change_set(maximum=60)
    reaction = next(item for item in change_set["edits"] if item["object_kind"] == "reaction")
    reaction["payload"][field] = value
    with pytest.raises(ValueError, match=message):
        _stage_routine(change_set)


def test_routine_rejects_wrong_target_and_adapter():
    target = _routine_change_set()
    reaction = next(item for item in target["edits"] if item["object_kind"] == "reaction")
    reaction["payload"]["bundle"][0]["parameters"] = {"brightness": 0.5}
    with pytest.raises(ValueError, match="Light target"):
        _stage_routine(target)
    adapter = _routine_change_set()
    actuator = next(item for item in adapter["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["channels"][0]["actuation_adapter_id"] = "other"
    with pytest.raises(ValueError, match="compatible core binding"):
        _stage_routine(adapter)
