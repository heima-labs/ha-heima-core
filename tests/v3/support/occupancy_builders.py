"""Reusable Layer-2 evidence and numeric Formula fixtures."""

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition


def evidence_sensor(sensor_id: str, where: Location) -> SensorDefinition:
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(f"binary_sensor.{sensor_id}")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        where,
        f"occupancy.evidence.motion.{sensor_id}",
        physical_evidence_admission="immediate",
        correlation_group=sensor_id,
    )


def _edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def _location_spec(where):
    return {**where, "zone_id": None, "room_ids": None}


def numeric_sensor_edit(sensor_id, where, *, unit="lx"):
    return _edit(
        "sensor",
        sensor_id,
        {
            "sensor_id": sensor_id,
            "binding": {
                "kind": "state_read_binding",
                "entity_id": f"sensor.{sensor_id}",
                "source": "state",
            },
            "where": _location_spec(where),
            "fact_type": f"room_signal.illuminance_{sensor_id}",
            "interpretation": {"kind": "numeric_interpretation"},
            "device_id": None,
            "related_opening_id": None,
            "unit": unit,
            "unit_contract": {
                "source_unit": unit,
                "canonical_unit": unit,
                "source_unit_authority": "ha_state_metadata",
                "conversion_ref": None,
            },
            "max_source_age": None,
            "numeric_bounds": None,
            "expected_device_class": None,
            "expected_state_class": None,
            "reliability": 1.0,
            "physical_evidence_admission": None,
            "physical_evidence_vacancy": None,
            "recovery_observation": "none",
            "correlation_group": None,
            "display_name": None,
        },
    )


def hysteresis_edit(fusion_id, sensor_id, where, *, direction="below", unit="lx"):
    return _edit(
        "fusion_rule",
        fusion_id,
        {
            "fusion_id": fusion_id,
            "inputs": [
                {
                    "fact_type": f"room_signal.illuminance_{sensor_id}",
                    "where": _location_spec(where),
                    "previous_cycle": False,
                },
                {
                    "fact_type": f"room_signal.dark_{fusion_id}",
                    "where": _location_spec(where),
                    "previous_cycle": True,
                },
            ],
            "strategy": {
                "kind": "formula_strategy",
                "formula_id": "numeric.hysteresis_condition.v1",
                "configuration": {
                    "source_unit": unit,
                    "direction": direction,
                    "entry_threshold": 20.0 if direction == "below" else 40.0,
                    "exit_threshold": 40.0 if direction == "below" else 20.0,
                },
            },
            "produces": f"room_signal.dark_{fusion_id}",
            "where": _location_spec(where),
            "stability": None,
        },
    )
