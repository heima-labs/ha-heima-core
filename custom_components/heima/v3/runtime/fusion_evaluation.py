"""Pure same-cycle evaluation of the four closed generic Fusion strategies."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import fsum

from ..contracts.confidence import categorical_confidence, combined_confidence
from ..contracts.house_facts import HouseFact
from .fusion_staging import (
    DirectStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)


@dataclass(frozen=True, slots=True)
class FusionEvaluation:
    value: object = None
    confidence: float | None = None
    contract_violation: bool = False

    @property
    def available(self) -> bool:
        return self.confidence is not None


def _available_confidence(fact: HouseFact) -> float:
    confidence = fact.how.confidence
    assert confidence is not None
    return confidence


def evaluate_generic_fusion(rule: FusionRule, inputs: Sequence[HouseFact]) -> FusionEvaluation:
    """Consume ordered, already resolved facts; no I/O or source lookup."""
    if type(rule) is not FusionRule or len(inputs) != len(rule.inputs):
        raise ValueError("Fusion evaluation requires the staged input sequence")
    for ref, fact in zip(rule.inputs, inputs, strict=True):
        if (
            type(fact) is not HouseFact
            or fact.fact_type != ref.fact_type
            or fact.where != ref.where
        ):
            raise ValueError("Fusion input does not match its staged FactRef")
    strategy = rule.strategy
    if type(strategy) is DirectStrategy:
        fact = inputs[0]
        return (
            FusionEvaluation(fact.value, fact.how.confidence)
            if fact.how.available
            else FusionEvaluation()
        )
    if type(strategy) is PrecedenceStrategy:
        for fact in inputs:
            if fact.how.available:
                return FusionEvaluation(fact.value, fact.how.confidence)
        return FusionEvaluation()
    if type(strategy) not in (UnanimityStrategy, WeightedQuorumStrategy):
        raise TypeError("Formula Fusion uses its registered core evaluator")
    considered = tuple(
        (ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if fact.how.available
    )
    if not considered:
        return FusionEvaluation()
    if any(type(fact.value) is not bool for _, fact in considered):
        return FusionEvaluation(contract_violation=True)
    if type(strategy) is UnanimityStrategy:
        if len(considered) < strategy.min_available:
            return FusionEvaluation()
        true_votes = all(fact.value for _, fact in considered)
        if true_votes:
            confidence = combined_confidence(
                tuple(_available_confidence(fact) for _, fact in considered), "min"
            )
        else:
            confidence = combined_confidence(
                tuple(_available_confidence(fact) for _, fact in considered if not fact.value),
                "max",
            )
        return FusionEvaluation(true_votes, confidence)
    assert type(strategy) is WeightedQuorumStrategy
    total = fsum(strategy.weights.get(ref, 1.0) for ref, _ in considered)
    if total < strategy.min_available_weight:
        return FusionEvaluation()
    support = fsum(strategy.weights.get(ref, 1.0) for ref, fact in considered if fact.value)
    outcome = support >= strategy.threshold
    winning = support if outcome else total - support
    return FusionEvaluation(outcome, categorical_confidence(winning, total))
