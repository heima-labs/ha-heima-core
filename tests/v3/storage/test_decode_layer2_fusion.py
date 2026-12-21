"""Non-Formula Fusion declarations reload before a fresh DAG staging pass."""

import json
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FusionRule,
    PrecedenceStrategy,
    Stability,
    UnanimityStrategy,
    WeightedQuorumStrategy,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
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
from custom_components.heima.v3.storage.decode_layer2_fusion import (
    decode_layer2_nonformula_fusions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms

ROOM = Location("room", room_id="living")
HOUSE = Location("casa")
REF = FactRef("motion.seen", ROOM)


def _archive(strategy):
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("motion", StateReadBinding("binary_sensor.motion")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        ROOM,
        "motion.seen",
    )
    where = ROOM if type(strategy) is DirectStrategy else HOUSE
    stability = (
        Stability(Window(2), Window(3), Window(4))
        if type(strategy) in (UnanimityStrategy, WeightedQuorumStrategy)
        else Window(2)
    )
    rule = FusionRule("activity", (REF,), strategy, "activity.visible", where, stability)
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            (sensor,),
            (rule,),
            (),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    return read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    ), candidate


@pytest.mark.parametrize(
    "strategy",
    [
        DirectStrategy(),
        PrecedenceStrategy(),
        UnanimityStrategy(1),
        WeightedQuorumStrategy({REF: 2.0}, threshold=1.5, min_available_weight=1.0),
    ],
)
def test_nonformula_fusion_restages_with_same_semantics(strategy):
    archive, original = _archive(strategy)
    decoded = decode_layer2_nonformula_fusions(archive)
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    sensors = stage_sensor_candidates(
        original.sensors.sensors,
        rooms=rooms,
        zones=zones,
        topology=stage_topology((), rooms=rooms),
    )
    staged = stage_fusion_candidates(decoded.rules, sensors=sensors, rooms=rooms, zones=zones)
    assert staged.semantic_fingerprints == original.fusions.semantic_fingerprints
    assert staged.evaluation_order == original.fusions.evaluation_order
    assert type(decoded.rules[0].strategy) is type(strategy)
    with pytest.raises(ValueError, match="no staged state producer"):
        empty = stage_sensor_candidates(
            (), rooms=rooms, zones=zones, topology=stage_topology((), rooms=rooms)
        )
        stage_fusion_candidates(decoded.rules, sensors=empty, rooms=rooms, zones=zones)


def _tamper(archive, edit):
    root = json.loads(archive.definitions_bytes)
    edit(root["$fields"]["fusions"][0])
    return replace(archive, definitions_bytes=canonical_json_bytes(root))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda item: item.update({"$type": "unknown"}), "unknown type"),
        (lambda item: item["$fields"].pop("stability"), "field set"),
        (lambda item: item["$fields"].update({"inputs": {}}), "inputs need an array"),
        (
            lambda item: item["$fields"]["strategy"].update({"$type": "unknown"}),
            "unsupported strategy",
        ),
        (
            lambda item: item["$fields"]["inputs"][0]["$fields"].update(
                {"previous_cycle": "false"}
            ),
            "temporal input flag",
        ),
    ],
)
def test_unknown_fusion_archive_shape_rejects(edit, error):
    archive, _ = _archive(DirectStrategy())
    with pytest.raises((TypeError, ValueError), match=error):
        decode_layer2_nonformula_fusions(_tamper(archive, edit))


@given(st.floats(min_value=0.1, max_value=10, allow_nan=False, allow_infinity=False))
@settings(max_examples=15)
def test_property_quorum_weight_survives_archive_decode(weight):
    archive, original = _archive(WeightedQuorumStrategy({REF: weight}, threshold=0.1))
    decoded = decode_layer2_nonformula_fusions(archive)
    assert decoded.rules[0].strategy.weights[REF] == original.fusions.rules[0].strategy.weights[REF]
