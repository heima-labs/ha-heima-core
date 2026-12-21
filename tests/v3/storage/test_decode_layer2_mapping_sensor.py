"""Mapping Sensor restart decode preserves observation and source semantics."""

import json
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.mapping_interpretation import (
    NO_DEFAULT,
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.recovery_generation_handoff import (
    compose_recovery_generation_handoff,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from custom_components.heima.v3.storage.decode_layer2_mapping_sensor import (
    decode_layer2_mapping_sensors,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.occupancy_builders import evidence_sensor
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms


def _archive(*, default=NO_DEFAULT, source="state", key="on", sensor=None):
    binding = (
        StateReadBinding("binary_sensor.power")
        if source == "state"
        else AttributeReadBinding("sensor.power", "status")
    )
    sensor = sensor or SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("power", binding),
            stage_mapping_interpretation({key: True}, default=default),
        ),
        Location("casa"),
        "lab.power",
        max_source_age=Window(30),
        recovery_observation="power_evidence" if source == "state" else "observed",
    )
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            (sensor,),
            (),
            (),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    return archive, candidate


@pytest.mark.parametrize("source", ["state", "attribute"])
@pytest.mark.parametrize("default", [NO_DEFAULT, False])
def test_mapping_sensor_restages_with_same_semantics_and_recovery_role(source, default):
    archive, original = _archive(default=default, source=source)
    decoded = decode_layer2_mapping_sensors(archive)
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    staged = stage_sensor_candidates(decoded.sensors, rooms=rooms, zones=zones, topology=topology)
    assert staged.semantic_fingerprints == original.sensors.semantic_fingerprints
    assert decoded.sensors[0].sensor_input.decode("on").value.value is True
    handoff = compose_recovery_generation_handoff("layer2-g1", staged, ())
    assert [(member.kind, member.member_key) for member in handoff.observation_set.members] == [
        ("power_evidence" if source == "state" else "sensor", "power")
    ]


def _tamper(archive, edit):
    root = json.loads(archive.definitions_bytes)
    edit(root["$fields"]["sensors"][0])
    return replace(archive, definitions_bytes=canonical_json_bytes(root))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda item: item.update({"$type": "unknown"}), "unknown type"),
        (lambda item: item["$fields"].pop("recovery_observation"), "field set"),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"].update(
                {"$type": "unknown"}
            ),
            "unknown type",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"][
                "$fields"
            ].update({"mapping": {"$map": [["on", {"$type": "bad", "value": True}]]}}),
            "prepared values",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"].update(
                {"unit_contract": {"unknown": True}}
            ),
            "unit contract",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"][
                "$fields"
            ].update({"default": {"$type": "PreparedPayload", "value": None}}),
            "CA4-154 output",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"][
                "$fields"
            ].update({"mapping": {"$map": [["on", {"$type": "PreparedPayload", "value": 1}]]}}),
            "CA4-154 output",
        ),
        (
            lambda item: item["$fields"]["sensor_input"]["$fields"]["interpretation"][
                "$fields"
            ].update(
                {
                    "mapping": {
                        "$map": [
                            ["on", {"$type": "PreparedPayload", "value": True}],
                            ["on", {"$type": "PreparedPayload", "value": False}],
                        ]
                    }
                }
            ),
            "duplicate keys",
        ),
    ],
)
def test_unknown_mapping_sensor_archive_shape_rejects(edit, error):
    archive, _ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_mapping_sensors(_tamper(archive, edit))


@given(st.text(alphabet="abc", min_size=1, max_size=10))
@settings(max_examples=15)
def test_property_mapping_key_survives_archive_decode(key):
    archive, _ = _archive(key=key)
    decoded = decode_layer2_mapping_sensors(archive)
    assert decoded.sensors[0].sensor_input.decode(key).value.value is True


@pytest.mark.parametrize(
    ("sensor", "vacancy"),
    [(None, None), (evidence_sensor("pir", Location("room", room_id="living")), "required")],
)
def test_archive_sensor_without_vacancy_field_restages_with_default(sensor, vacancy):
    archive, original = _archive(sensor=sensor)
    legacy = _tamper(archive, lambda item: item["$fields"].pop("physical_evidence_vacancy"))
    decoded = decode_layer2_mapping_sensors(legacy)
    assert decoded.sensors[0].physical_evidence_vacancy == vacancy
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    staged = stage_sensor_candidates(decoded.sensors, rooms=rooms, zones=zones, topology=topology)
    assert staged.semantic_fingerprints == original.sensors.semantic_fingerprints
