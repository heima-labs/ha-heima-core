"""Fusion producers are unique and ordered before a candidate can run."""

from dataclasses import replace
from itertools import permutations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.formula_registry import (
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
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
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    ResolvedPhysicalEvidencePlan,
    register_physical_evidence_formula,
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
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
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


def _stage(
    *rules,
    sensors=None,
    formulas=None,
    core_context_claims=(),
    zone_room_ids=frozenset({"living", "bed"}),
    openings=(),
):
    rooms = stage_rooms(
        (Room("living", None, "Living", 0), Room("bed", None, "Bedroom", 0)),
        ha_area_names={},
    )
    zones = stage_zones((Zone("ground", "Ground", zone_room_ids),), (), rooms=rooms)
    sensor_defs = (
        (
            _sensor("motion", "motion.seen", LIVING),
            _sensor("door", "door.open", BED),
        )
        if sensors is None
        else sensors
    )
    topology = stage_topology(openings, rooms=rooms)
    candidate = stage_sensor_candidates(sensor_defs, rooms=rooms, zones=zones, topology=topology)
    return stage_fusion_candidates(
        tuple(rules),
        sensors=candidate,
        rooms=rooms,
        zones=zones,
        topology=topology,
        formulas=formulas,
        core_context_claims=core_context_claims,
    )


@pytest.mark.parametrize(
    "claim",
    (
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


def test_fusion_semantic_fingerprint_uses_order_only_for_ordered_strategy():
    left = FactRef("motion.seen", LIVING)
    right = FactRef("door.open", BED)
    quorum = _rule("q", (left, right), "house.quorum", strategy=WeightedQuorumStrategy({}))
    reversed_quorum = _rule("q", (right, left), "house.quorum", strategy=WeightedQuorumStrategy({}))
    assert (
        _stage(quorum).semantic_fingerprints["q"]
        == _stage(reversed_quorum).semantic_fingerprints["q"]
    )
    ordered = _rule("q", (left, right), "house.quorum")
    reversed_ordered = _rule("q", (right, left), "house.quorum")
    assert (
        _stage(ordered).semantic_fingerprints["q"]
        != _stage(reversed_ordered).semantic_fingerprints["q"]
    )


def test_fusion_semantic_fingerprint_changes_with_stability_and_spatial_coverage():
    ref = FactRef("motion.seen", ZONE)
    original = _rule("zone", (ref,), "motion.copy", ZONE, DirectStrategy())
    delayed = _rule("zone", (ref,), "motion.copy", ZONE, DirectStrategy(), Window(1))
    sensors = (_sensor("motion", "motion.seen", ZONE),)
    first = _stage(original, sensors=sensors)
    assert (
        first.semantic_fingerprints["zone"]
        != _stage(delayed, sensors=sensors).semantic_fingerprints["zone"]
    )
    reduced = _stage(original, sensors=sensors, zone_room_ids=frozenset({"living"}))
    assert first.semantic_fingerprints["zone"] != reduced.semantic_fingerprints["zone"]
    with pytest.raises(TypeError):
        first.semantic_fingerprints["zone"] = "altered"
    room_to_zone = _rule(
        "zone",
        (FactRef("motion.seen", LIVING),),
        "motion.zone",
        ZONE,
        UnanimityStrategy(1),
    )
    assert (
        _stage(room_to_zone).semantic_fingerprints["zone"]
        != _stage(room_to_zone, zone_room_ids=frozenset({"living"})).semantic_fingerprints["zone"]
    )


def _formulas(*, validator=None, declarer=None, min_inputs=1, version="1"):
    registry = CoreFormulaRegistry()
    register_physical_evidence_formula(registry)
    registry.register(
        RegisteredFormula(
            "test.formula",
            version,
            min_inputs,
            "inherit_input",
            lambda configuration: configuration,
            declarer or (lambda _compiled, _partial: FactValueContract("boolean")),
            validator
            or (
                lambda _rule, _strategy, compiled, _inputs, _topology: ResolvedFormulaPlan(
                    compiled, FactValueContract("boolean")
                )
            ),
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


def test_cooking_heat_fusion_uses_aggregate_id_and_boolean_room_contract():
    input_ref = FactRef("motion.seen", LIVING)
    rule = _rule(
        "burners",
        (input_ref,),
        "appliance.cooking_heat_source_active.burners",
        LIVING,
        DirectStrategy(),
    )
    candidate = _stage(rule)
    assert candidate.value_contracts[(rule.produces, LIVING)] == FactValueContract("boolean")


@pytest.mark.parametrize(
    "fact_type,where",
    [
        ("appliance.cooking_heat_source_active", LIVING),
        ("appliance.cooking_heat_source_active.other", LIVING),
        ("appliance.cooking_heat_source_active.burners", HOUSE),
    ],
)
def test_cooking_heat_fusion_invalid_identity_or_scope_rejects(fact_type, where):
    input_where = HOUSE if where == HOUSE else LIVING
    rule = _rule(
        "burners",
        (FactRef("motion.seen", input_where),),
        fact_type,
        where,
        DirectStrategy(),
    )
    sensors = (_sensor("motion", "motion.seen", input_where),)
    with pytest.raises(ValueError, match="Cooking heat source"):
        _stage(rule, sensors=sensors)


def test_cooking_heat_fusion_requires_boolean_output_contract():
    categorical = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("mode", StateReadBinding("sensor.mode")),
            stage_mapping_interpretation({"on": "active"}),
        ),
        LIVING,
        "oven.mode",
    )
    rule = _rule(
        "burners",
        (FactRef("oven.mode", LIVING),),
        "appliance.cooking_heat_source_active.burners",
        LIVING,
        DirectStrategy(),
    )
    with pytest.raises(ValueError, match="Cooking heat source.*boolean"):
        _stage(rule, sensors=(categorical,))


def test_cooking_heat_sensor_and_fusion_cannot_claim_same_room_stream():
    cooktop = _sensor("cooktop", "appliance.cooking_heat_source_active.cooktop", LIVING)
    motion = _sensor("motion", "motion.seen", LIVING)
    rule = _rule(
        "cooktop",
        (FactRef("motion.seen", LIVING),),
        cooktop.fact_type,
        LIVING,
        DirectStrategy(),
    )
    with pytest.raises(ValueError, match="Duplicate Sensor/Fusion state producer"):
        _stage(rule, sensors=(cooktop, motion))


def test_formula_declares_output_before_validating_self_memory_in_dag_order():
    seen = []
    boolean = FactValueContract("boolean")

    def declare(_compiled, partial):
        seen.append(("declare", partial))
        assert partial == (boolean, None)
        return boolean

    def validate(_rule, _strategy, compiled, inputs, _topology):
        seen.append(("validate", tuple(item.contract for item in inputs)))
        assert tuple(item.contract for item in inputs) == (boolean, boolean)
        return ResolvedFormulaPlan(compiled, boolean, frozenset({1}))

    registry = CoreFormulaRegistry()
    registry.register(
        RegisteredFormula(
            formula_id="core.memory",
            implementation_version="1",
            min_inputs=1,
            confidence_mode="inherit_input",
            compile_configuration=lambda payload: payload,
            declare_output_contract=declare,
            validate_binding=validate,
            compute=lambda _facts, _compiled: None,
        )
    )
    registry.freeze()
    rule = _rule(
        "memory",
        (FactRef("motion.seen", LIVING), FactRef("house.memory", HOUSE, True)),
        "house.memory",
        HOUSE,
        FormulaStrategy("core.memory"),
    )
    candidate = _stage(rule, formulas=registry)
    assert seen == [("declare", (boolean, None)), ("validate", (boolean, boolean))]
    assert candidate.value_contracts[("house.memory", HOUSE)] == boolean


def test_formula_receives_exact_sensor_profile_and_fingerprints_resolved_plan():
    seen = []

    def validate(_rule, _strategy, _compiled, inputs, topology):
        (source,) = inputs
        seen.append((source, topology.fingerprint))
        return ResolvedFormulaPlan(
            (source.physical_evidence_admission, source.correlation_group),
            FactValueContract("boolean"),
        )

    registry = _formulas(validator=validate)
    rule = _rule(
        "physical",
        (FactRef("occupancy.evidence.motion.motion", LIVING),),
        "occupancy.physical",
        LIVING,
        FormulaStrategy("test.formula"),
    )
    sensor = replace(
        _sensor("motion", "occupancy.evidence.motion.motion", LIVING),
        physical_evidence_admission="corroborating",
        correlation_group="motion",
    )
    first = _stage(rule, sensors=(sensor,), formulas=registry)
    assert seen[-1][0].producer_kind == "sensor"
    assert seen[-1][0].producer_id == "motion"
    assert seen[-1][0].contract == FactValueContract("boolean")
    assert seen[-1][0].physical_evidence_admission == "corroborating"
    assert seen[-1][0].correlation_group == "motion"
    same = _stage(rule, sensors=(sensor,), formulas=registry)
    assert same.semantic_fingerprints["physical"] == first.semantic_fingerprints["physical"]
    changed = _stage(
        rule,
        sensors=(replace(sensor, physical_evidence_admission="immediate"),),
        formulas=registry,
    )
    assert changed.semantic_fingerprints["physical"] != first.semantic_fingerprints["physical"]
    changed_group = _stage(
        rule,
        sensors=(replace(sensor, correlation_group="other"),),
        formulas=registry,
    )
    assert (
        changed_group.semantic_fingerprints["physical"] != first.semantic_fingerprints["physical"]
    )
    unrelated = _stage(
        rule,
        sensors=(sensor, _sensor("door", "door.open", BED)),
        formulas=registry,
    )
    assert unrelated.semantic_fingerprints["physical"] == first.semantic_fingerprints["physical"]


def test_registered_physical_evidence_formula_stages_enriched_plan_and_directional_stability():
    registry = CoreFormulaRegistry()
    register_physical_evidence_formula(registry)
    registry.freeze()
    config = {
        "bindings": [
            {
                "input_index": index,
                "role": role,
                "true_weight": 1.0,
                "false_weight": 1.0,
                "required_for_false": index == 0,
            }
            for index, role in enumerate(("primary", "supporting"))
        ],
        "true_threshold": 1.5,
        "false_threshold": 1.0,
    }
    rule = _rule(
        "physical",
        (
            FactRef("occupancy.evidence.motion.motion", LIVING),
            FactRef("occupancy.evidence.contact.contact", LIVING),
        ),
        "occupancy.physical",
        LIVING,
        FormulaStrategy("physical_evidence.weighted_evidence", config),
        Stability(to_false=Window(120)),
    )
    motion = replace(
        _sensor("motion", "occupancy.evidence.motion.motion", LIVING),
        physical_evidence_admission="immediate",
        correlation_group="motion",
    )
    contact = replace(
        _sensor("contact", "occupancy.evidence.contact.contact", LIVING),
        physical_evidence_admission="corroborating",
        correlation_group="contact",
    )
    first = _stage(rule, sensors=(motion, contact), formulas=registry)
    plan = first.formula_plans["physical"].binding
    assert type(plan.configuration) is ResolvedPhysicalEvidencePlan
    assert tuple(item.correlation_group for item in plan.configuration.bindings) == (
        "motion",
        "contact",
    )
    changed = _stage(
        rule,
        sensors=(motion, replace(contact, correlation_group="linked")),
        formulas=registry,
    )
    assert first.semantic_fingerprints["physical"] != changed.semantic_fingerprints["physical"]


def test_registered_physical_evidence_compiler_failure_keeps_typed_error():
    registry = CoreFormulaRegistry()
    register_physical_evidence_formula(registry)
    registry.freeze()
    rule = _rule(
        "physical",
        (
            FactRef("occupancy.evidence.motion.motion", LIVING),
            FactRef("occupancy.evidence.contact.contact", LIVING),
        ),
        "occupancy.physical",
        LIVING,
        FormulaStrategy(
            "physical_evidence.weighted_evidence",
            {"bindings": [], "true_threshold": 1.5, "false_threshold": 1.0},
        ),
        Stability(to_false=Window(120)),
    )
    sensors = (
        replace(
            _sensor("motion", "occupancy.evidence.motion.motion", LIVING),
            physical_evidence_admission="immediate",
            correlation_group="motion",
        ),
        replace(
            _sensor("contact", "occupancy.evidence.contact.contact", LIVING),
            physical_evidence_admission="corroborating",
            correlation_group="contact",
        ),
    )

    with pytest.raises(StagingFailure) as caught:
        _stage(rule, sensors=sensors, formulas=registry)

    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == ("required", "/configuration/bindings", {}, "layer2", "fusion_rule", "physical")


@pytest.mark.parametrize(
    ("kind", "admission", "group", "valid"),
    [
        ("sensor", None, None, True),
        ("sensor", "immediate", "group", True),
        ("sensor", "immediate", None, False),
        ("fusion", "immediate", "group", False),
        ("sensor", "unknown", "group", False),
        ("sensor", None, "group", False),
    ],
)
def test_staged_formula_input_accepts_only_sensor_evidence_profile(kind, admission, group, valid):
    if valid:
        staged = StagedFormulaInput(
            FactValueContract("boolean"), kind, "producer", admission, group
        )
        assert staged.correlation_group == group
    else:
        with pytest.raises(ValueError):
            StagedFormulaInput(FactValueContract("boolean"), kind, "producer", admission, group)


def test_formula_reads_only_frozen_topology_and_fingerprints_selected_opening():
    def validate(_rule, _strategy, _compiled, _inputs, topology):
        selected = topology.opening("window")
        assert selected.room_id == "living"
        return ResolvedFormulaPlan(selected.fingerprint, FactValueContract("boolean"))

    registry = _formulas(validator=validate)
    rule = _rule(
        "solar",
        (FactRef("motion.seen", LIVING),),
        "solar.exposed",
        LIVING,
        FormulaStrategy("test.formula"),
    )
    north = Opening("window", "living", "window", "north")
    first = _stage(rule, openings=(north,), formulas=registry)
    east = _stage(rule, openings=(replace(north, orientation="east"),), formulas=registry)
    assert first.semantic_fingerprints["solar"] != east.semantic_fingerprints["solar"]
    unrelated = _stage(
        rule,
        openings=(north, Opening("other", "bed", "window", "west")),
        formulas=registry,
    )
    assert first.semantic_fingerprints["solar"] == unrelated.semantic_fingerprints["solar"]
    assert (
        _stage(rule, openings=(north,), formulas=registry).semantic_fingerprints["solar"]
        == first.semantic_fingerprints["solar"]
    )


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
@settings(max_examples=12)
def test_property_resolved_sensor_group_has_stable_distinct_formula_fingerprint(group):
    registry = _formulas(
        validator=lambda _r, _s, _c, inputs, _t: ResolvedFormulaPlan(
            inputs[0].correlation_group, FactValueContract("boolean")
        )
    )
    rule = _rule(
        "physical",
        (FactRef("occupancy.evidence.motion.motion", LIVING),),
        "occupancy.physical",
        LIVING,
        FormulaStrategy("test.formula"),
    )
    sensor = replace(
        _sensor("motion", "occupancy.evidence.motion.motion", LIVING),
        physical_evidence_admission="corroborating",
        correlation_group=group,
    )
    first = _stage(rule, sensors=(sensor,), formulas=registry).semantic_fingerprints["physical"]
    same = _stage(rule, sensors=(sensor,), formulas=registry).semantic_fingerprints["physical"]
    other = _stage(
        rule,
        sensors=(replace(sensor, correlation_group=group + "x"),),
        formulas=registry,
    ).semantic_fingerprints["physical"]
    assert first == same
    assert first != other


def test_formula_validator_cannot_change_declared_output_contract():
    rule = _rule(
        "f",
        (FactRef("motion.seen", LIVING),),
        "house.formula",
        HOUSE,
        FormulaStrategy("test.formula"),
    )
    with pytest.raises(ValueError, match="declared output contract"):
        _stage(
            rule,
            formulas=_formulas(
                validator=lambda _r, _s, compiled, _inputs, _topology: ResolvedFormulaPlan(
                    compiled, FactValueContract("numeric", canonical_unit="1")
                )
            ),
        )


def test_formula_cannot_declare_structured_output():
    rule = _rule(
        "f",
        (FactRef("motion.seen", LIVING),),
        "house.formula",
        HOUSE,
        FormulaStrategy("test.formula"),
    )
    with pytest.raises(ValueError, match="structured output"):
        _stage(
            rule,
            formulas=_formulas(
                declarer=lambda _compiled, _partial: FactValueContract(
                    "structured", schema_id="household.guest_stay.v1"
                )
            ),
        )


def test_fusion_semantic_fingerprint_tracks_quorum_policy_and_formula_version():
    ref = FactRef("motion.seen", LIVING)
    quorum = _rule("q", (ref,), "house.quorum", strategy=WeightedQuorumStrategy({}))
    changed = _rule("q", (ref,), "house.quorum", strategy=WeightedQuorumStrategy({ref: 2.0}))
    assert _stage(quorum).semantic_fingerprints["q"] != _stage(changed).semantic_fingerprints["q"]
    formula = _rule("f", (ref,), "house.formula", strategy=FormulaStrategy("test.formula"))
    first = _stage(formula, formulas=_formulas(version="1"))
    second = _stage(formula, formulas=_formulas(version="2"))
    assert first.semantic_fingerprints["f"] != second.semantic_fingerprints["f"]


@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=20), st.integers(min_value=1, max_value=20))
def test_property_quorum_fingerprint_ignores_input_order_but_tracks_weights(
    left_weight, right_weight
):
    left = FactRef("motion.seen", LIVING)
    right = FactRef("door.open", BED)
    strategy = WeightedQuorumStrategy({left: float(left_weight), right: float(right_weight)})
    forward = _rule("q", (left, right), "house.quorum", strategy=strategy)
    reverse = _rule("q", (right, left), "house.quorum", strategy=strategy)
    original = _stage(forward).semantic_fingerprints["q"]
    assert original == _stage(reverse).semantic_fingerprints["q"]
    changed = _rule(
        "q",
        (left, right),
        "house.quorum",
        strategy=WeightedQuorumStrategy({left: float(left_weight + 1), right: float(right_weight)}),
    )
    assert original != _stage(changed).semantic_fingerprints["q"]


def test_chained_fusion_dag_is_sorted_independent_of_input_order():
    first = _rule("a", (FactRef("motion.seen", LIVING),), "motion.copy", LIVING, DirectStrategy())
    second = _rule("b", (FactRef("motion.copy", LIVING), FactRef("door.open", BED)), "house.active")
    third = _rule("c", (FactRef("house.active", HOUSE),), "house.flag", HOUSE, DirectStrategy())
    for order in permutations((first, second, third)):
        candidate = _stage(*order)
        assert candidate.evaluation_order == ("a", "b", "c")
        assert candidate.recompute_order_by_id == {
            "a": ("a", "b", "c"),
            "b": ("b", "c"),
            "c": ("c",),
        }
    assert len(candidate.producers.state_claims) == 6  # includes the core casa no-input claim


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

    def validate(rule, strategy, compiled, inputs, _topology):
        seen.append((rule.fusion_id, strategy.formula_id, compiled))
        assert tuple(item.contract for item in inputs) == (FactValueContract("boolean"),)
        with pytest.raises(TypeError):
            compiled["nested"][0]["value"] = 4
        return ResolvedFormulaPlan(compiled, FactValueContract("boolean"))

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
    assert plan.binding.configuration["nested"][0]["value"] == 3


def test_formula_previous_cycle_requires_exact_authorized_self_memory():
    permitted = _formulas(
        validator=lambda _rule, _strategy, compiled, _inputs, _topology: ResolvedFormulaPlan(
            compiled, FactValueContract("boolean"), frozenset({1})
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
        validator=lambda _rule, _strategy, compiled, _inputs, _topology: ResolvedFormulaPlan(
            compiled, FactValueContract("boolean"), destination_rule="first_input"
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
    with pytest.raises(StagingFailure) as caught:
        _stage(rule, formulas=_formulas(validator=lambda *_args: None))
    assert (caught.value.code, caught.value.object_id) == ("invalid_type", "f")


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
    b = _rule("b", (FactRef("door.open", BED),), "door.b", BED, DirectStrategy(), Window(5))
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
@given(st.lists(st.integers(min_value=0, max_value=8), min_size=1, max_size=6, unique=True))
def test_property_independent_fusions_have_stable_sorted_order(ids):
    rules = tuple(
        _rule(f"f{number}", (FactRef("motion.seen", LIVING),), f"copy.value_{number}")
        for number in ids
    )
    assert _stage(*rules).evaluation_order == tuple(sorted(rule.fusion_id for rule in rules))
