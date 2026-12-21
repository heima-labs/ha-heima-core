"""Shared builders extracted from runtime/test_sensor_staging.py."""

from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import Zone, stage_zones
from tests.v3.support.room_builders import stage_test_rooms


def build_rooms():
    return stage_test_rooms(
        (Room("living", "living", "Living", 0), Room("bed", "bed", "Bedroom", 1)),
        ha_area_names={},
    )


def mapped(sensor_id="sensor-a", entity_id=None):
    return stage_sensor_input(
        StagedSensorRead(
            sensor_id, StateReadBinding(f"sensor.{sensor_id}" if entity_id is None else entity_id)
        ),
        stage_mapping_interpretation({"on": True}, default=False),
    )


def numeric(sensor_id="temperature"):
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    contract = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    return stage_sensor_input(
        StagedSensorRead(sensor_id, StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=contract,
        expected_unit="°C",
        staged_source_unit="°C",
    )


def stage(*sensors, openings=(), zone_rooms=None):
    rooms = build_rooms()
    zones = (Zone("ground", "Ground", frozenset(zone_rooms)),) if zone_rooms is not None else ()
    return stage_sensor_candidates(
        tuple(sensors),
        rooms=rooms,
        zones=stage_zones(zones, (), rooms=rooms),
        topology=stage_topology(openings, rooms=rooms),
    )
