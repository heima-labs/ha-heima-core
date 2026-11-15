"""Prepare one fresh isolated I3 lab database; no HA credential is needed."""

import asyncio
from pathlib import Path
from typing import Any

from custom_components.heima.v3.adapters.ha.reaction_resources import (
    reaction_descriptor_labels,
)
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot

DB = Path(__file__).parent / "config" / "heima_v3.sqlite3"


def edit(kind: str, object_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def change_set() -> dict[str, Any]:
    candidate: dict[str, Any] = {
        "base_composed_generation_id": None,
        "edits": [
            edit(
                "room",
                "lab_room",
                {
                    "room_id": "lab_room",
                    "ha_area_id": None,
                    "display_name": "Lab Room",
                    "floor": 0,
                    "enclosure": "interior",
                },
            ),
            edit(
                "sensor",
                "lab_motion",
                {
                    "sensor_id": "lab_motion",
                    "binding": {
                        "kind": "state_read_binding",
                        "entity_id": "binary_sensor.heima_v3_motion",
                        "source": "state",
                    },
                    "where": {
                        "scope": "room",
                        "room_id": "lab_room",
                        "zone_id": None,
                        "room_ids": None,
                    },
                    "fact_type": "occupancy.evidence.motion.lab_motion",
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
                    "correlation_group": "lab-pir",
                    "recovery_observation": "observed",
                    "display_name": None,
                },
            ),
            edit(
                "actuator",
                "lab_light",
                {
                    "actuator_id": "lab_light",
                    "entity_id": "light.heima_v3_light",
                    "where": {
                        "scope": "room",
                        "room_id": "lab_room",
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
        ],
    }
    candidate["edits"].append(
        edit(
            "sensor",
            "lab_casa_motion",
            {
                "sensor_id": "lab_casa_motion",
                "binding": {
                    "kind": "state_read_binding",
                    "entity_id": "binary_sensor.heima_v3_casa_motion",
                    "source": "state",
                },
                "where": {
                    "scope": "casa",
                    "room_id": None,
                    "zone_id": None,
                    "room_ids": None,
                },
                "fact_type": "occupancy.evidence.motion.lab_casa_motion",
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
                "correlation_group": "lab-casa-pir",
                "recovery_observation": "observed",
                "display_name": None,
            },
        )
    )
    for scope, fusion_id, sensor_id, dwell in (
        ("room", "lab_room_physical", "lab_motion", 120),
        ("casa", "lab_casa_physical", "lab_casa_motion", 120),
    ):
        where = {
            "scope": scope,
            "room_id": "lab_room" if scope == "room" else None,
            "zone_id": None,
            "room_ids": None,
        }
        candidate["edits"].append(
            edit(
                "fusion_rule",
                fusion_id,
                {
                    "fusion_id": fusion_id,
                    "inputs": [
                        {
                            "fact_type": f"occupancy.evidence.motion.{sensor_id}",
                            "where": where,
                            "previous_cycle": False,
                        }
                    ],
                    "strategy": {
                        "kind": "formula_strategy",
                        "formula_id": "physical_evidence.weighted_evidence",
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
                    },
                    "produces": "occupancy.physical",
                    "where": where,
                    "stability": {
                        "kind": "stability",
                        "to_true": None,
                        "to_false": {"seconds": dwell},
                        "unavailable_grace": None,
                    },
                },
            )
        )
    candidate["edits"].sort(key=lambda item: (item["object_kind"], item["object_id"]))
    return candidate


async def main() -> None:
    runtime = await start_ha_runtime(DB)
    try:
        if runtime.stored_composition is not None:
            raise RuntimeError("I3 lab preparation needs a fresh isolated database")
        requested = change_set()
        decoded = decode_change_set(requested)
        registry = stage_change_set(
            decoded,
            RegistryHASnapshot(
                {},
                (),
                frozenset(),
                frozenset(),
                {"light.heima_v3_light": "Heima V3 light"},
            ),
        )
        preview = stage_change_set_preview(registry, labels=reaction_descriptor_labels())
        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="heima.i3_lab",
            operation_id="heima-v3-i3-lab-first-start",
            change_set_fingerprint=fingerprint_change_set(requested),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        print(manifest.composed_generation_id)
    finally:
        await runtime.aclose()


if __name__ == "__main__":
    asyncio.run(main())
