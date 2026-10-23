"""Resolve one staged Fusion input sequence from in-memory cycle views."""

from collections.abc import Callable

from ..contracts.fact_state import state_identity_key
from ..contracts.house_facts import HouseFact
from .fusion_staging import FactRef, FormulaStrategy, FusionRule
from .previous_cycle import PreviousCycleSnapshot
from .state_acceptance import StateAcceptanceCoordinator

type FactRefRead = Callable[[FactRef], HouseFact | None]
type UnavailableFact = Callable[[FactRef], HouseFact]


def resolve_fusion_inputs(
    rule: FusionRule,
    *,
    read_current: FactRefRead,
    read_previous: FactRefRead,
    unavailable: UnavailableFact,
) -> tuple[HouseFact, ...]:
    """Keep fixed positions; absent reads become unavailable only for evaluation.

    The caller binds these ports to its sealed previous-cycle and current
    in-memory views. The fallback must be built through a trusted staged
    producer; this function never admits or publishes it.
    """
    if type(rule) is not FusionRule:
        raise TypeError("Fusion input resolution requires a staged rule")
    if not callable(read_current) or not callable(read_previous) or not callable(unavailable):
        raise TypeError("Fusion input resolution requires in-memory read and fallback ports")
    resolved: list[HouseFact] = []
    for ref in rule.inputs:
        if ref.previous_cycle and (
            type(rule.strategy) is not FormulaStrategy
            or ref.fact_type != rule.produces
            or ref.where != rule.where
        ):
            raise ValueError("Previous-cycle Fusion input must be exact formula self-memory")
        fact = read_previous(ref) if ref.previous_cycle else read_current(ref)
        if fact is None:
            fact = unavailable(ref)
            if type(fact) is not HouseFact or fact.how.available:
                raise ValueError("Missing Fusion input requires an unavailable fact")
        if (
            type(fact) is not HouseFact
            or fact.fact_type != ref.fact_type
            or fact.where != ref.where
        ):
            raise ValueError("Resolved Fusion input differs from its staged FactRef")
        resolved.append(fact)
    return tuple(resolved)


def resolve_fusion_from_live_state(
    rule: FusionRule,
    *,
    states: StateAcceptanceCoordinator,
    previous: PreviousCycleSnapshot,
    unavailable: UnavailableFact,
) -> tuple[HouseFact, ...]:
    """Bind current state and sealed prior view without HA or storage reads."""
    if type(states) is not StateAcceptanceCoordinator:
        raise TypeError("Fusion current reads require the state coordinator")
    if type(previous) is not PreviousCycleSnapshot:
        raise TypeError("Fusion prior reads require a sealed snapshot")

    def read_current(ref: FactRef) -> HouseFact | None:
        transition = states.current(state_identity_key(ref.fact_type, ref.where))
        return None if transition is None else transition.fact

    def read_previous(ref: FactRef) -> HouseFact | None:
        return previous.read(state_identity_key(ref.fact_type, ref.where))

    return resolve_fusion_inputs(
        rule, read_current=read_current, read_previous=read_previous, unavailable=unavailable
    )
