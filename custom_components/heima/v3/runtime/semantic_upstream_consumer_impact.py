"""Classify validated Layer-4 upstream bindings across semantic generations."""

from .composed_impact import ComposedImpactEntry
from .fact_consumer_impact import FactConsumerBinding, ProducerValueSignature
from .fact_consumer_inventory import aggregate_fact_consumer_impacts
from .semantic_dag_staging import SemanticClaimKey
from .semantic_static_candidate import StagedSemanticStaticCandidate


def compare_semantic_upstream_input_impacts(
    active: StagedSemanticStaticCandidate,
    candidate: StagedSemanticStaticCandidate,
    *,
    directly_edited_ids: frozenset[str] = frozenset(),
    impacted_producer_ids: frozenset[str] = frozenset(),
) -> tuple[ComposedImpactEntry, ...]:
    """Propagate producer meaning through exact, staged semantic input edges.

    The caller stages both candidates and identifies directly edited objects.
    Their own edits are absent from the impact record, but their changed
    outputs still affect consumers. Any validated previous-cycle binding is
    included in the exact source inventory as well.
    """
    if (
        type(active) is not StagedSemanticStaticCandidate
        or type(candidate) is not StagedSemanticStaticCandidate
    ):
        raise TypeError("Semantic impact needs two staged candidates")
    if type(directly_edited_ids) is not frozenset or any(
        type(resolver_id) is not str for resolver_id in directly_edited_ids
    ):
        raise TypeError("Direct edits need immutable resolver ids")
    if type(impacted_producer_ids) is not frozenset or any(
        type(resolver_id) is not str for resolver_id in impacted_producer_ids
    ):
        raise TypeError("Impacted producers need immutable resolver ids")

    def signatures(
        staged: StagedSemanticStaticCandidate,
    ) -> dict[SemanticClaimKey, ProducerValueSignature]:
        resolved = {item.definition.resolver_id: item for item in staged.resolved_definitions}
        return {
            (node.output.fact_type, node.output.where): ProducerValueSignature(
                staged.value_contracts[(node.output.fact_type, node.output.where)],
                resolved[node.resolver_id].execution_fingerprint,
            )
            for node in staged.dag.ordered_nodes
        }

    active_signatures = signatures(active)
    candidate_signatures = signatures(candidate)
    changed_sources = {
        key
        for key, signature in active_signatures.items()
        if candidate_signatures.get(key) != signature
    }
    active_nodes = active.dag.ordered_nodes
    active_ids = {node.resolver_id for node in active_nodes}
    if not impacted_producer_ids <= active_ids:
        raise ValueError("Impacted producer is absent from the active semantic DAG")
    changed_sources.update(
        (node.output.fact_type, node.output.where)
        for node in active_nodes
        if node.resolver_id in impacted_producer_ids
    )
    definitions = {
        item.definition.resolver_id: item.definition for item in active.resolved_definitions
    }
    bindings: list[FactConsumerBinding] = []
    for node in active_nodes:
        sources = {
            (binding.fact_type, binding.where)
            for binding in definitions[node.resolver_id].input_bindings
            if binding.origin == "semantic"
        }
        for source in sorted(sources, key=lambda key: (key[0], key[1].key)):
            bindings.append(
                FactConsumerBinding(
                    "layer4", node.resolver_id, source, active_signatures[source].value_contract
                )
            )
        if any(source in changed_sources for source in sources):
            changed_sources.add((node.output.fact_type, node.output.where))

    impacts = aggregate_fact_consumer_impacts(
        tuple(bindings),
        active_signatures,
        candidate_signatures,
        impacted_source_keys=frozenset(changed_sources),
    )
    return tuple(entry for entry in impacts if entry.consumer_id not in directly_edited_ids)
