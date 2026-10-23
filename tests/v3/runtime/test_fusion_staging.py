"""Fusion producers are unique and ordered before a candidate can run."""

from itertools import permutations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import Zone, stage_zones

LIVING = Location("room", room_id="living")
BED = Location("room", room_id="bed")
HOUSE = Location("casa")
ZONE = Location("zone", zone_id="ground")


def _sensor(name, fact_type, where):
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(name, StateReadBinding(f"binary_sensor.{name}")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        where,
        fact_type,
    )


def _stage(*rules, sensors=None):
    rooms = stage_rooms(
        (Room("living", None, "Living", 0), Room("bed", None, "Bedroom", 0)),
        ha_area_names={},
    )
    zones = stage_zones((Zone("ground", "Ground", frozenset({"living", "bed"})),), (), rooms=rooms)
    sensor_defs = (
        (
            _sensor("motion", "motion.seen", LIVING),
            _sensor("door", "door.open", BED),
        )
        if sensors is None
        else sensors
    )
    candidate = stage_sensor_candidates(
        sensor_defs, rooms=rooms, zones=zones, topology=stage_topology((), rooms=rooms)
    )
    return stage_fusion_candidates(tuple(rules), sensors=candidate, rooms=rooms, zones=zones)


def _rule(name, inputs, produces, where=HOUSE, strategy=None):
    return FusionRule(
        name, tuple(inputs), PrecedenceStrategy() if strategy is None else strategy, produces, where
    )


def test_chained_fusion_dag_is_sorted_independent_of_input_order():
    first = _rule("a", (FactRef("motion.seen", LIVING),), "motion.copy", LIVING, DirectStrategy())
    second = _rule("b", (FactRef("motion.copy", LIVING), FactRef("door.open", BED)), "house.active")
    third = _rule("c", (FactRef("house.active", HOUSE),), "house.flag", HOUSE, DirectStrategy())
    for order in permutations((first, second, third)):
        candidate = _stage(*order)
        assert candidate.evaluation_order == ("a", "b", "c")
        assert len(candidate.producers.state_claims) == 5


def test_duplicate_output_id_missing_input_and_cycles_rejected():
    first = _rule("a", (FactRef("motion.seen", LIVING),), "motion.copy", LIVING)
    with pytest.raises(ValueError, match="Duplicate Fusion id"):
        _stage(first, _rule("a", (FactRef("door.open", BED),), "door.copy", BED))
    with pytest.raises(ValueError, match="Duplicate Sensor/Fusion"):
        _stage(_rule("a", (FactRef("door.open", BED),), "motion.seen", LIVING))
    with pytest.raises(ValueError, match="no staged state producer"):
        _stage(_rule("a", (FactRef("unknown.value", HOUSE),), "house.value"))
    with pytest.raises(ValueError, match="cycle"):
        _stage(
            _rule("a", (FactRef("house.b", HOUSE),), "house.a"),
            _rule("b", (FactRef("house.a", HOUSE),), "house.b"),
        )


def test_strategy_arity_weight_and_location_gates():
    with pytest.raises(ValueError, match="same-location"):
        _stage(_rule("a", (FactRef("motion.seen", LIVING),), "house.copy", HOUSE, DirectStrategy()))
    with pytest.raises(ValueError, match="min_available"):
        _stage(
            _rule("a", (FactRef("motion.seen", LIVING),), "house.vote", HOUSE, UnanimityStrategy(2))
        )
    with pytest.raises(ValueError, match="unknown input or invalid weight"):
        _stage(
            _rule(
                "a",
                (FactRef("motion.seen", LIVING),),
                "house.vote",
                HOUSE,
                WeightedQuorumStrategy({FactRef("door.open", BED): 2.0}),
            )
        )
    with pytest.raises(ValueError, match="threshold"):
        _stage(
            _rule(
                "a",
                (FactRef("motion.seen", LIVING),),
                "house.vote",
                HOUSE,
                WeightedQuorumStrategy({}, threshold=2.0),
            )
        )
    with pytest.raises(ValueError, match="total configured weight"):
        left, right = FactRef("motion.seen", LIVING), FactRef("door.open", BED)
        _stage(
            _rule(
                "a",
                (left, right),
                "house.vote",
                HOUSE,
                WeightedQuorumStrategy({left: 1e308, right: 1e308}),
            )
        )
    with pytest.raises(ValueError, match="does not cover"):
        _stage(
            _rule(
                "a",
                (FactRef("motion.seen", LIVING), FactRef("door.open", BED)),
                "room.vote",
                LIVING,
                UnanimityStrategy(1),
            )
        )
    assert _stage(
        _rule(
            "a",
            (FactRef("motion.seen", LIVING), FactRef("door.open", BED)),
            "zone.vote",
            ZONE,
            UnanimityStrategy(1),
        )
    ).evaluation_order == ("a",)


def test_precedence_allows_fallback_source_at_coarser_location():
    sensor = _sensor("house", "house.fallback", HOUSE)
    candidate = _stage(
        _rule("fallback", (FactRef("house.fallback", HOUSE),), "room.estimate", LIVING),
        sensors=(sensor,),
    )
    assert candidate.evaluation_order == ("fallback",)


def test_temporal_or_unregistered_formula_rule_is_rejected():
    with pytest.raises(ValueError, match="Previous-cycle"):
        _stage(_rule("memory", (FactRef("house.memory", HOUSE, True),), "house.memory"))
    with pytest.raises(ValueError, match="registered core formula"):
        _stage(
            _rule(
                "formula",
                (FactRef("motion.seen", LIVING),),
                "house.formula",
                HOUSE,
                FormulaStrategy("f"),
            )
        )


@settings(max_examples=20)
@given(st.lists(st.integers(min_value=0, max_value=8), min_size=1, max_size=6, unique=True))
def test_property_independent_fusions_have_stable_sorted_order(ids):
    rules = tuple(
        _rule(f"f{number}", (FactRef("motion.seen", LIVING),), f"copy.value_{number}")
        for number in ids
    )
    assert _stage(*rules).evaluation_order == tuple(sorted(rule.fusion_id for rule in rules))
