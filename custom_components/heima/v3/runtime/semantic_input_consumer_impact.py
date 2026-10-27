"""Project validated Layer-4 input bindings into Layer-0 impact entries."""

from ..contracts.canonical_json import canonical_json_bytes
from .composed_impact import ComposedImpactEntry, ImpactClassification
from .fact_consumer_impact import FactConsumerBinding
from .registry_candidate import RegistryCandidate
from .registry_fact_consumer_impact import compare_registry_fact_consumers
from .semantic_static_candidate import (
    StagedSemanticLayer2Input,
    StagedSemanticStaticCandidate,
)
from .semantic_upstream_consumer_impact import compare_semantic_upstream_input_impacts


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


def compare_semantic_input_impacts(
    active_semantic: StagedSemanticStaticCandidate,
    candidate_semantic: StagedSemanticStaticCandidate,
    active_layer2: RegistryCandidate,
    candidate_layer2: RegistryCandidate,
    *,
    directly_edited_ids: frozenset[str] = frozenset(),
) -> tuple[ComposedImpactEntry, ...]:
    """Classify lower and upstream inputs with transitive semantic propagation.

    Both semantic candidates are validated against their corresponding Layer-2
    candidates by their owners. The result is the Layer-4 part of a future
    complete composed impact record, not a full cross-layer preview.
    """
    if type(candidate_semantic) is not StagedSemanticStaticCandidate:
        raise TypeError("Semantic impact needs a staged candidate generation")
    lower = compare_semantic_layer2_input_impacts(active_semantic, active_layer2, candidate_layer2)
    upstream = compare_semantic_upstream_input_impacts(
        active_semantic,
        candidate_semantic,
        directly_edited_ids=directly_edited_ids,
        impacted_producer_ids=frozenset(entry.consumer_id for entry in lower),
    )
    grouped: dict[str, list[ComposedImpactEntry]] = {}
    for entry in (*lower, *upstream):
        if entry.consumer_id not in directly_edited_ids:
            grouped.setdefault(entry.consumer_id, []).append(entry)
    result: list[ComposedImpactEntry] = []
    for consumer_id, entries in sorted(grouped.items()):
        classification: ImpactClassification = (
            "breaking"
            if any(entry.classification == "breaking" for entry in entries)
            else "semantic_only"
        )
        causes = sorted({entry.cause for entry in entries})
        result.append(
            ComposedImpactEntry(
                "layer4",
                consumer_id,
                classification,
                causes[0] if len(causes) == 1 else canonical_json_bytes(causes).decode("utf-8"),
            )
        )
    return tuple(result)
