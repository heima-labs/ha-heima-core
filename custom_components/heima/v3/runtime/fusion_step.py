"""Prepare one Fusion rule's fresh candidate and ephemeral stability decision."""

from collections.abc import Mapping
from dataclasses import dataclass

from ..contracts.fact_state import state_identity_key
from ..contracts.location import Location
from .formula_registry import CoreFormulaRegistry, RegisteredFormula
from .fusion_fact import FusionFactResult, build_fusion_fact
from .fusion_inputs import resolve_fusion_from_live_state
from .fusion_stability import (
    FusionStabilityDecision,
    FusionStabilityState,
    advance_fusion_stability,
    callback_matches,
)
from .fusion_staging import FactRef, FormulaStrategy, FusionCandidate
from .fusion_unavailable import unavailable_fusion_input
from .previous_cycle import PreviousCycleSnapshot
from .state_acceptance import StateAcceptanceCoordinator, StateCycleContext
from .state_producers import FixedSourceStateProducer, VariableRouteStateProducer

type InputProducer = FixedSourceStateProducer | VariableRouteStateProducer
type InputProducerKey = tuple[str, Location]


@dataclass(frozen=True, slots=True)
class FusionRuleStep:
    candidate: FusionFactResult
    stability: FusionStabilityDecision


def prepare_fusion_step(
    fusion_id: str,
    *,
    candidate: FusionCandidate,
    cycle: StateCycleContext,
    states: StateAcceptanceCoordinator,
    previous: PreviousCycleSnapshot,
    input_producers: Mapping[InputProducerKey, InputProducer],
    output_producer: VariableRouteStateProducer,
    formulas: CoreFormulaRegistry | None,
    runtime_state: FusionStabilityState,
    now_seconds: float,
    callback_token: int | None = None,
) -> FusionRuleStep | None:
    """Read fresh inputs; return intents without arming or admitting a fact."""
    if type(candidate) is not FusionCandidate or type(cycle) is not StateCycleContext:
        raise TypeError("Fusion step requires a staged candidate and active cycle context")
    if type(runtime_state) is not FusionStabilityState:
        raise TypeError("Fusion step requires an ephemeral runtime state")
    generation = cycle.generation
    generation_id = generation.manifest.composed_generation_id
    if callback_token is not None and not callback_matches(
        runtime_state, callback_token, generation_id
    ):
        return None
    rule = candidate.by_id[fusion_id]

    def unavailable(ref: FactRef):
        producer = input_producers[(ref.fact_type, ref.where)]
        return unavailable_fusion_input(
            ref, producer, generation, when=cycle.when, correlation_id=cycle.correlation_id
        )

    inputs = resolve_fusion_from_live_state(
        rule, states=states, previous=previous, unavailable=unavailable
    )
    formula: RegisteredFormula | None = None
    formula_plan = candidate.formula_plans.get(fusion_id)
    if type(rule.strategy) is FormulaStrategy:
        if type(formulas) is not CoreFormulaRegistry:
            raise ValueError("Formula Fusion step requires a frozen core registry")
        formula = formulas.resolve(rule.strategy.formula_id)
    raw = build_fusion_fact(
        rule,
        inputs,
        formula=formula,
        formula_plan=formula_plan,
        producer=output_producer,
        generation=generation,
        when=cycle.when,
        correlation_id=cycle.correlation_id,
    )
    prior = states.current(state_identity_key(rule.produces, rule.where))
    stability = advance_fusion_stability(
        rule,
        raw.built.fact,
        None if prior is None else prior.fact,
        runtime_state,
        now_seconds=now_seconds,
        generation_id=generation_id,
        callback_token=callback_token,
    )
    return FusionRuleStep(raw, stability)
