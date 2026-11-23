"""Resolve staged physical occupancy after the Layer-2 cycle barrier."""

from collections.abc import Callable, Mapping

from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.house_facts import HouseFact
from ..contracts.location import Location
from .semantic_static_candidate import StagedSemanticStaticCandidate
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
    StateCycleContext,
)
from .state_producers import FixedSourceStateProducer


def resolve_physical_occupancy_cycle(
    semantic: StagedSemanticStaticCandidate,
    states: StateAcceptanceCoordinator,
    cycle: StateCycleContext,
    ports: Mapping[tuple[str, Location], FixedSourceStateProducer],
    forward: Callable[[AcceptedStateTransition], None],
    *,
    baseline_target: FactIdentityKey | None = None,
    can_admit_baseline: Callable[[HouseFact, AppendOrder], bool] | None = None,
    on_casa_state: Callable[[str, str | None, float | None], None] | None = None,
) -> None:
    """Translate exact current physical facts through the staged occupancy DAG."""
    states.require_input_barrier(cycle)
    definitions = {
        item.definition.resolver_id: item.definition for item in semantic.resolved_definitions
    }
    for node in semantic.dag.ordered_nodes:
        definition = definitions[node.resolver_id]
        if definition.resolver_kind_id not in ("room_occupancy", "casa_occupancy"):
            continue
        binding = definition.input_bindings[0]
        source = states.current(state_identity_key(binding.fact_type, binding.where))
        physical = None if source is None else source.fact
        available = physical is not None and physical.how.available
        value = (
            ("present" if physical.value is True else "absent")
            if available and physical is not None
            else None
        )
        confidence = physical.how.confidence if available and physical is not None else None
        output_key = state_identity_key(node.output.fact_type, node.output.where)
        transition = states.accept(
            cycle,
            ports[(node.output.fact_type, node.output.where)],
            value=value,
            confidence=confidence,
            available=available,
            evidence={
                "route": (
                    "physical_continued"
                    if physical is not None and physical.how.evidence.get("continued") is True
                    else "physical"
                )
            }
            if available
            else {},
            force_assertion=output_key == baseline_target,
            can_admit_baseline=can_admit_baseline,
        )
        if transition is not None:
            forward(transition)
        if definition.resolver_kind_id == "casa_occupancy" and on_casa_state is not None:
            on_casa_state(node.resolver_id, value, confidence)
