"""Project validated Layer-4 input bindings into Layer-0 impact entries."""

from .composed_impact import ComposedImpactEntry
from .fact_consumer_impact import FactConsumerBinding
from .registry_candidate import RegistryCandidate
from .registry_fact_consumer_impact import compare_registry_fact_consumers
from .semantic_static_candidate import (
    StagedSemanticLayer2Input,
    StagedSemanticStaticCandidate,
)


def compare_semantic_layer2_input_impacts(
    active_semantic: StagedSemanticStaticCandidate,
    active_layer2: RegistryCandidate,
    candidate_layer2: RegistryCandidate,
) -> tuple[ComposedImpactEntry, ...]:
    """Classify exact Layer-2 inputs of already staged active Layer-4 claims.

    The static candidate retained these contracts in its validating pass.
    Semantic-origin upstream claims require a separate Layer-4 signature
    comparison and are intentionally outside this Layer-2 projection.
    """
    if type(active_semantic) is not StagedSemanticStaticCandidate:
        raise TypeError("Semantic impact needs a staged active semantic candidate")
    inputs = active_semantic.layer2_inputs
    if type(inputs) is not tuple:
        raise TypeError("Semantic impact needs immutable staged inputs")
    bindings: list[FactConsumerBinding] = []
    for item in inputs:
        if type(item) is not StagedSemanticLayer2Input:
            raise TypeError("Semantic impact needs validated Layer-2 inputs")
        StagedSemanticLayer2Input.__post_init__(item)
        bindings.append(
            FactConsumerBinding(
                "layer4",
                item.resolver_id,
                (item.binding.fact_type, item.binding.where),
                item.required_contract,
            )
        )
    return compare_registry_fact_consumers(tuple(bindings), active_layer2, candidate_layer2)
