"""Shared first-start change-set builders for V3 tests."""

from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview as _stage_first_start_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationKey,
    HaInventorySnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from tests.v3.support.room_builders import room_inputs


def stage_first_start_preview(*args, **kwargs):
    return _stage_first_start_preview(*args, labels=reaction_descriptor_labels(), **kwargs)


def decode_first_start_with_rooms(change_set):
    """Supply the stored Room input for tests that edit a decoded candidate."""
    decoded = decode_change_set(change_set)
    inventory, answers = room_inputs((Room("living", "living", "Living", 0),))
    return replace(
        decoded,
        definitions=replace(
            decoded.definitions,
            inventory_snapshot=inventory,
            derivation_answers=answers,
        ),
    )


def stage_first_start_change_set(change_set, *, area_names, states, room_answers=None):
    decoded = decode_change_set(change_set)
    room_ids = set(area_names) or {"living"}
    decoded = replace(
        decoded,
        definitions=replace(
            decoded.definitions,
            inventory_snapshot=HaInventorySnapshot(
                areas=tuple((room_id, None) for room_id in sorted(room_ids))
            ),
            derivation_answers=tuple(
                DerivationAnswer(
                    DerivationKey("ha_area", room_id),
                    {
                        "/display_name": area_names.get(room_id, room_id.title()),
                        **({} if room_answers is None else room_answers.get(room_id, {})),
                    },
                )
                for room_id in sorted(room_ids)
            ),
        ),
    )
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


def make_edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def make_change_set():
    return {
        "base_composed_generation_id": None,
        "edits": [
            make_edit(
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
            make_edit(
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
            make_edit(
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


def physical_room_change_set():
    return make_change_set()


def physical_room_and_casa_change_set():
    change_set = physical_room_change_set()
    casa_sensor = make_edit(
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


def sample_states():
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


def routine_change_set(*, member_count=1, power=False, maximum=None):
    change_set = physical_room_and_casa_change_set()
    actuator = next(item for item in change_set["edits"] if item["object_id"] == "lamp")
    actuator["payload"]["hold_duration"] = {"seconds": 1800}
    subject = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}
    change_set["edits"].extend(
        (
            {
                **make_edit(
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
                **make_edit(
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


def stage_routine(change_set, *, area_names=None):
    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(
        change_set, area_names={} if area_names is None else area_names, states=sample_states()
    )
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)
