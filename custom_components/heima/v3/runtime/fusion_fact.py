"""Compose one already resolved Fusion rule into a generation-fenced HouseFact."""

from collections.abc import Sequence
from dataclasses import dataclass

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.house_facts import FactBuildResult, HouseFact
from ..contracts.instants import EvidenceInstant
from .formula_registry import FormulaEvaluation, RegisteredFormula, evaluate_formula_result
from .fusion_evaluation import FusionEvaluation, evaluate_generic_fusion
from .fusion_route import fusion_route_fingerprint
from .fusion_staging import FormulaStrategy, FusionRule, StagedFormulaPlan
from .state_producers import PreparedStateProducerGeneration, VariableRouteStateProducer


@dataclass(frozen=True, slots=True)
class FusionFactResult:
    built: FactBuildResult
    producer_contract_violation: bool


def build_fusion_fact(
    rule: FusionRule,
    inputs: Sequence[HouseFact],
    *,
    formula: RegisteredFormula | None,
    formula_plan: StagedFormulaPlan | None,
    producer: VariableRouteStateProducer,
    generation: PreparedStateProducerGeneration,
    when: EvidenceInstant,
    correlation_id: str,
) -> FusionFactResult:
    """Build before queue admission; caller owns diagnostic and stability handoffs."""
    if type(producer) is not VariableRouteStateProducer:
        raise TypeError("Fusion needs a bound variable-route analyzer producer")
    producer.require_generation(generation)
    registration = producer.registration
    if (
        registration.claim.fact_type != rule.produces
        or registration.claim.where != rule.where
        or registration.source.source_id != rule.fusion_id
        or registration.source.kind != "analyzer"
    ):
        raise ValueError("Fusion producer does not match its staged rule")
    evaluated: FusionEvaluation | FormulaEvaluation
    if type(rule.strategy) is FormulaStrategy:
        if (
            type(formula) is not RegisteredFormula
            or type(formula_plan) is not StagedFormulaPlan
            or formula.formula_id != formula_plan.formula_id
            or formula.implementation_version != formula_plan.implementation_version
            or formula.formula_id != rule.strategy.formula_id
            or formula_plan.configuration_json != canonical_json_bytes(rule.strategy.configuration)
        ):
            raise ValueError("Formula runtime binding differs from staged version")
        if len(inputs) != len(rule.inputs) or any(
            type(fact) is not HouseFact
            or fact.fact_type != ref.fact_type
            or fact.where != ref.where
            for ref, fact in zip(rule.inputs, inputs, strict=True)
        ):
            raise ValueError("Formula inputs do not match staged FactRefs")
        evaluated = evaluate_formula_result(formula, inputs, formula_plan.binding)
    else:
        if formula is not None or formula_plan is not None:
            raise ValueError("Generic Fusion must not receive a Formula binding")
        evaluated = evaluate_generic_fusion(rule, inputs)
    route = fusion_route_fingerprint(rule, inputs)
    built = producer.build(
        value=evaluated.value,
        when=when,
        correlation_id=correlation_id,
        confidence=evaluated.confidence,
        available=evaluated.available,
        route_fingerprint=route,
    )
    return FusionFactResult(built, evaluated.contract_violation)
