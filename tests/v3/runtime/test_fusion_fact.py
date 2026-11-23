"""Fusion evaluation, route and active producer form one ordinary HouseFact."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource, FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.formula_registry import (
    CategoricalFormulaResult,
    InheritedFormulaResult,
    RegisteredFormula,
    ResolvedFormulaPlan,
)
from custom_components.heima.v3.runtime.fusion_fact import build_fusion_fact
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    StagedFormulaPlan,
    UnanimityStrategy,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_producers import (
    InactiveProducerGeneration,
    VariableRouteStateProducerRegistration,
    prepare_state_producer_generation,
)

WHERE = Location("room", room_id="living")
WHEN = "2026-10-23T12:00:00.000000+00:00"
CLAIM = StaticStateClaim("room.derived", WHERE, "layer2.registry")


def _generation(source_id="fusion"):
    manifest = ComposedGenerationManifest(
        "g",
        None,
        tuple(
            LayerGenerationRef(layer, layer + "-id", layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        WHEN,
    )
    composition = compose_fact_producers(
        type_claims=(FactTypeClaim(CLAIM.fact_type, CLAIM.owner_id, "state"),),
        state_claims=(CLAIM,),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    source = FactSourceFingerprint("analyzer", source_id, None, "heima", "semantic", None)
    return prepare_state_producer_generation(
        manifest,
        composition,
        (),
        variable_registrations=(VariableRouteStateProducerRegistration(CLAIM, source),),
    )


def _input(value=True, confidence=0.6):
    return build_house_fact(
        fact_type="room.input",
        value=value if confidence is not None else None,
        where=WHERE,
        when=WHEN,
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence,
        available=confidence is not None,
    ).fact


def _rule(strategy):
    return FusionRule("fusion", (FactRef("room.input", WHERE),), strategy, CLAIM.fact_type, WHERE)


def _build(rule, inputs, *, formula=None, plan=None, active=True, source_id="fusion"):
    generation = _generation(source_id)
    current = {"value": generation if active else None}
    producer = generation.bind_variable(CLAIM, lambda: current["value"])
    return build_fusion_fact(
        rule,
        inputs,
        formula=formula,
        formula_plan=plan,
        producer=producer,
        generation=generation,
        when=WHEN,
        correlation_id="cycle",
    )


def test_generic_fusion_builds_analyzer_fact_with_cycle_route():
    result = _build(_rule(DirectStrategy()), (_input(22.0, 0.4),))
    fact = result.built.fact
    assert (fact.fact_type, fact.value, fact.where) == (CLAIM.fact_type, 22.0, WHERE)
    assert (fact.how.available, fact.how.confidence) == (True, 0.4)
    assert fact.how.source.kind == "analyzer"
    assert fact.how.source.source_id == "fusion"
    assert len(fact.how.source.route_fingerprint) == 64
    assert not result.producer_contract_violation


def test_missing_and_invalid_boolean_inputs_preserve_distinct_diagnostics():
    rule = _rule(UnanimityStrategy(1))
    missing = _build(rule, (_input(confidence=None),))
    assert not missing.built.fact.how.available
    assert not missing.producer_contract_violation
    invalid = _build(rule, (_input("unknown"),))
    assert not invalid.built.fact.how.available
    assert invalid.producer_contract_violation


def test_formula_uses_staged_version_and_result_boundary():
    rule = _rule(FormulaStrategy("core.test"))
    contract = FactValueContract("categorical", ("derived",))
    formula = RegisteredFormula(
        "core.test",
        "1",
        1,
        "inherit_input",
        lambda _config: None,
        lambda _compiled, _partial: contract,
        lambda _rule, _strategy, _config, _contracts: ResolvedFormulaPlan(None, contract),
        lambda _facts, _config: InheritedFormulaResult("derived", 0),
    )
    plan = StagedFormulaPlan("core.test", "1", b"null", ResolvedFormulaPlan(None, contract))
    result = _build(rule, (_input(),), formula=formula, plan=plan)
    assert (result.built.fact.value, result.built.fact.how.confidence) == ("derived", 0.6)
    with pytest.raises(ValueError, match="staged version"):
        _build(
            rule,
            (_input(),),
            formula=formula,
            plan=StagedFormulaPlan("core.test", "2", b"null", ResolvedFormulaPlan(None, contract)),
        )
    with pytest.raises(ValueError, match="staged version"):
        _build(
            rule,
            (_input(),),
            formula=formula,
            plan=StagedFormulaPlan("core.test", "1", b"{}", ResolvedFormulaPlan(None, contract)),
        )


def test_categorical_continuation_marks_only_continued_fact():
    rule = _rule(FormulaStrategy("core.test"))
    contract = FactValueContract("boolean")
    result_state = {"continued": True}
    formula = RegisteredFormula(
        "core.test",
        "1",
        1,
        "categorical",
        lambda _config: None,
        lambda _compiled, _partial: contract,
        lambda _rule, _strategy, plan, _inputs, _topology: ResolvedFormulaPlan(plan, contract),
        lambda _facts, _config: CategoricalFormulaResult(True, 0.0, 1.0, result_state["continued"]),
    )
    plan = StagedFormulaPlan("core.test", "1", b"null", ResolvedFormulaPlan(None, contract))
    continued = _build(rule, (_input(),), formula=formula, plan=plan).built.fact
    assert continued.how.evidence["continued"] is True
    result_state["continued"] = False
    fresh = _build(rule, (_input(),), formula=formula, plan=plan).built.fact
    assert "continued" not in fresh.how.evidence


def test_generation_and_input_shape_fail_before_fact_emission():
    with pytest.raises(InactiveProducerGeneration):
        _build(_rule(DirectStrategy()), (_input(),), active=False)
    with pytest.raises(ValueError, match="staged input sequence"):
        _build(_rule(DirectStrategy()), ())
    with pytest.raises(ValueError, match="staged rule"):
        _build(_rule(DirectStrategy()), (_input(),), source_id="other")
    with pytest.raises(ValueError, match="Formula binding"):
        _build(
            _rule(DirectStrategy()),
            (_input(),),
            plan=StagedFormulaPlan(
                "x", "1", b"null", ResolvedFormulaPlan(None, FactValueContract("boolean"))
            ),
        )


@settings(max_examples=20)
@given(st.integers(min_value=-100, max_value=100))
def test_property_generic_value_preserves_route_and_confidence(value):
    first = _build(_rule(DirectStrategy()), (_input(value, 0.5),)).built.fact
    second = _build(_rule(DirectStrategy()), (_input(0, 0.5),)).built.fact
    assert first.value == value
    assert first.how.source.route_fingerprint == second.how.source.route_fingerprint
    assert first.how.confidence == 0.5
