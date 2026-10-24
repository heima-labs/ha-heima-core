"""Fusion producers are unique and ordered before a candidate can run."""

from itertools import permutations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.formula_registry import (
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaBinding,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    Stability,
    UnanimityStrategy,
    WeightedQuorumStrategy,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.producer_staging import StaticStateClaim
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


def _stage(*rules, sensors=None, formulas=None, core_context_claims=()):
    rooms = stage_rooms(
        (Room("living", None, "Living", 0), Room("bed", None, "Bedroom", 0)),
        ha_area_names={},
    )
    zones = stage_zones(
        (Zone("ground", "Ground", frozenset({"living", "bed"})),), (), rooms=rooms
    )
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
    return stage_fusion_candidates(
        tuple(rules), sensors=candidate, rooms=rooms, zones=zones, formulas=formulas,
        core_context_claims=core_context_claims,
    )


@pytest.mark.parametrize(
    "claim",
    (
        "household.guest_stay",
        StaticStateClaim("other.fact", HOUSE, "layer2.registry"),
        StaticStateClaim("household.guest_stay", LIVING, "layer2.registry"),
        StaticStateClaim("household.guest_stay", HOUSE, "admin"),
    ),
)
def test_core_context_claim_requires_exact_identity(claim):
    with pytest.raises(ValueError, match="wrong identity"):
        _stage(core_context_claims=(claim,))


def test_duplicate_core_context_claim_rejects_candidate():
    claim = StaticStateClaim("household.guest_stay", HOUSE, "layer2.registry")
    with pytest.raises(ValueError, match="Duplicate core context"):
        _stage(core_context_claims=(claim, claim))


def _formulas(*, validator=None, min_inputs=1):
    registry = CoreFormulaRegistry()
    registry.register(
        RegisteredFormula(
            "test.formula",
            "1",
            min_inputs,
            "inherit_input",
            lambda configuration: configuration,
            validator
            or (lambda _rule, _strategy, compiled: ResolvedFormulaBinding(compiled)),
            lambda _facts, _compiled: None,
        )
    )
    registry.freeze()
    return registry


def _rule(name, inputs, produces, where=HOUSE, strategy=None, stability=None):
    return FusionRule(
        name,
        tuple(inputs),
        PrecedenceStrategy() if strategy is None else strategy,
        produces,
        where,
        stability,
    )


def test_chained_fusion_dag_is_sorted_independent_of_input_order():
    first = _rule(
        "a", (FactRef("motion.seen", LIVING),), "motion.copy", LIVING, DirectStrategy()
    )
    second = _rule(
        "b", (FactRef("motion.copy", LIVING), FactRef("door.open", BED)), "house.active"
    )
    third = _rule(
        "c", (FactRef("house.active", HOUSE),), "house.flag", HOUSE, DirectStrategy()
    )
    for order in permutations((first, second, third)):
        candidate = _stage(*order)
        assert candidate.evaluation_order == ("a", "b", "c")
        assert candidate.recompute_order_by_id == {
            "a": ("a", "b", "c"),
            "b": ("b", "c"),
            "c": ("c",),
        }
        assert len(candidate.producers.state_claims) == 5


def test_targeted_recompute_closure_deduplicates_diamond_and_excludes_sibling():
    first = _rule("a", (FactRef("motion.seen", LIVING),), "motion.copy", LIVING)
    left = _rule("b", (FactRef("motion.copy", LIVING),), "house.left")
    right = _rule("c", (FactRef("motion.copy", LIVING),), "house.right")
    joined = _rule(
        "d",
        (FactRef("house.left", HOUSE), FactRef("house.right", HOUSE)),
        "house.joined",
    )
    sibling = _rule("e", (FactRef("door.open", BED),), "house.sibling")
    candidate = _stage(joined, sibling, right, first, left)
    assert candidate.recompute_order_by_id == {
        "a": ("a", "b", "c", "d"),
        "b": ("b", "d"),
        "c": ("c", "d"),
        "d": ("d",),
        "e": ("e",),
    }
    with pytest.raises(TypeError):
        candidate.recompute_order_by_id["a"] = ()


@settings(max_examples=12)
@given(st.integers(min_value=1, max_value=7))
def test_property_chain_recompute_is_topological_suffix(length):
    rules = []
    for index in range(length):
        source = (
            FactRef("motion.seen", LIVING)
            if index == 0
            else FactRef(f"chain.value{index - 1}", HOUSE)
        )
        rules.append(_rule(f"rule{index}", (source,), f"chain.value{index}"))
    candidate = _stage(*reversed(rules))
    for index in range(length):
        assert candidate.recompute_order_by_id[f"rule{index}"] == tuple(
            f"rule{other}" for other in range(index, length)
        )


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
        _stage(
            _rule(
                "a",
                (FactRef("motion.seen", LIVING),),
                "house.copy",
                HOUSE,
                DirectStrategy(),
            )
        )
    with pytest.raises(ValueError, match="min_available"):
        _stage(
            _rule(
                "a",
                (FactRef("motion.seen", LIVING),),
                "house.vote",
                HOUSE,
                UnanimityStrategy(2),
            )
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


def test_formula_compiles_frozen_configuration_and_records_versioned_plan():
    seen = []

    def validate(rule, strategy, compiled):
        seen.append((rule.fusion_id, strategy.formula_id, compiled))
        with pytest.raises(TypeError):
            compiled["nested"][0]["value"] = 4
        return ResolvedFormulaBinding(compiled)

    source = {"nested": [{"value": 3}]}
    rule = _rule(
        "f",
        (FactRef("motion.seen", LIVING),),
        "house.formula",
        HOUSE,
        FormulaStrategy("test.formula", source),
    )
    candidate = _stage(rule, formulas=_formulas(validator=validate))
    source["nested"][0]["value"] = 8
    plan = candidate.formula_plans["f"]
    assert seen[0][:2] == ("f", "test.formula")
    assert plan.formula_id == "test.formula"
    assert plan.implementation_version == "1"
    assert plan.configuration_json == b'{"nested":[{"value":3}]}'
    assert plan.binding.compiled_configuration["nested"][0]["value"] == 3


def test_formula_previous_cycle_requires_exact_authorized_self_memory():
    permitted = _formulas(
        validator=lambda _rule, _strategy, compiled: ResolvedFormulaBinding(
            compiled, frozenset({1})
        )
    )
    rule = _rule(
        "memory",
        (FactRef("motion.seen", LIVING), FactRef("house.memory", HOUSE, True)),
        "house.memory",
        HOUSE,
        FormulaStrategy("test.formula"),
    )
    candidate = _stage(rule, formulas=permitted)
    assert candidate.evaluation_order == ("memory",)
    assert candidate.recompute_order_by_id["memory"] == ("memory",)
    assert candidate.stability_paths["memory"].to_true_path == ("memory",)
    with pytest.raises(ValueError, match="exact previous-cycle positions"):
        _stage(rule, formulas=_formulas())
    with pytest.raises(ValueError, match="exact previous-cycle positions"):
        _stage(
            _rule(
                "no_memory",
                (FactRef("motion.seen", LIVING),),
                "house.no_memory",
                HOUSE,
                FormulaStrategy("test.formula"),
            ),
            formulas=permitted,
        )
    with pytest.raises(ValueError, match="exact self-memory"):
        _stage(
            _rule(
                "wrong",
                (FactRef("motion.seen", LIVING), FactRef("house.other", HOUSE, True)),
                "house.memory",
                HOUSE,
                FormulaStrategy("test.formula"),
            ),
            formulas=permitted,
        )


def test_formula_destination_rule_is_core_declared():
    rule = _rule(
        "difference",
        (FactRef("motion.seen", LIVING), FactRef("door.open", BED)),
        "room.difference",
        LIVING,
        FormulaStrategy("test.formula"),
    )
    with pytest.raises(ValueError, match="does not cover"):
        _stage(rule, formulas=_formulas())
    first_input = _formulas(
        validator=lambda _rule, _strategy, compiled: ResolvedFormulaBinding(
            compiled, destination_rule="first_input"
        )
    )
    assert _stage(rule, formulas=first_input).evaluation_order == ("difference",)
    with pytest.raises(ValueError, match="first input"):
        _stage(
            _rule(
                "wrong",
                rule.inputs,
                "room.difference",
                BED,
                FormulaStrategy("test.formula"),
            ),
            formulas=first_input,
        )


def test_formula_registration_and_compilation_fail_closed():
    rule = _rule(
        "f",
        (FactRef("motion.seen", LIVING),),
        "house.formula",
        HOUSE,
        FormulaStrategy("test.formula"),
    )
    with pytest.raises(ValueError, match="available-input floor"):
        _stage(rule, formulas=_formulas(min_inputs=2))
    with pytest.raises(ValueError, match="not registered"):
        _stage(
            _rule("f", rule.inputs, rule.produces, HOUSE, FormulaStrategy("missing")),
            formulas=_formulas(),
        )
    with pytest.raises(ValueError, match="16 KiB"):
        _stage(
            _rule(
                "f",
                rule.inputs,
                rule.produces,
                HOUSE,
                FormulaStrategy("test.formula", {"x": "z" * 16384}),
            ),
            formulas=_formulas(),
        )
    with pytest.raises(TypeError, match="resolved binding"):
        _stage(rule, formulas=_formulas(validator=lambda *_args: None))


def test_stability_paths_sum_directional_delays_and_keep_instant_on():
    room = _rule(
        "room",
        (FactRef("motion.seen", LIVING),),
        "room.occupied",
        LIVING,
        UnanimityStrategy(1),
        Stability(to_false=Window(120), unavailable_grace=Window(30)),
    )
    zone = _rule(
        "zone",
        (FactRef("room.occupied", LIVING),),
        "zone.occupied",
        ZONE,
        UnanimityStrategy(1),
        Stability(to_false=Window(60)),
    )
    candidate = _stage(zone, room)
    path = candidate.stability_paths["zone"]
    assert path.to_true_delay is None
    assert path.to_true_path == ("room", "zone")
    assert path.to_false_delay == Window(180)
    assert path.to_false_path == ("room", "zone")


def test_symmetric_window_adds_to_both_paths_and_ties_are_deterministic():
    a = _rule(
        "a",
        (FactRef("motion.seen", LIVING),),
        "motion.a",
        LIVING,
        DirectStrategy(),
        Window(5),
    )
    b = _rule(
        "b", (FactRef("door.open", BED),), "door.b", BED, DirectStrategy(), Window(5)
    )
    combined = _rule(
        "combined",
        (FactRef("motion.a", LIVING), FactRef("door.b", BED)),
        "house.combined",
        HOUSE,
        UnanimityStrategy(1),
        Window(2),
    )
    summary = _stage(combined, b, a).stability_paths["combined"]
    assert summary.to_true_delay == Window(7)
    assert summary.to_false_delay == Window(7)
    assert summary.to_true_path == ("a", "combined")


def test_directional_stability_is_only_for_boolean_strategy():
    with pytest.raises(ValueError, match="boolean strategy"):
        _stage(
            _rule(
                "x",
                (FactRef("motion.seen", LIVING),),
                "motion.copy",
                LIVING,
                DirectStrategy(),
                Stability(to_false=Window(10)),
            )
        )


@settings(max_examples=20)
@given(
    st.lists(st.integers(min_value=0, max_value=8), min_size=1, max_size=6, unique=True)
)
def test_property_independent_fusions_have_stable_sorted_order(ids):
    rules = tuple(
        _rule(f"f{number}", (FactRef("motion.seen", LIVING),), f"copy.value_{number}")
        for number in ids
    )
    assert _stage(*rules).evaluation_order == tuple(
        sorted(rule.fusion_id for rule in rules)
    )
