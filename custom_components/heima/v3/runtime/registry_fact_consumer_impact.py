"""Compose exact Layer-2 producer signatures and transitive consumer impact."""

from .composed_impact import ComposedImpactEntry
from .fact_consumer_impact import FactConsumerBinding
from .fact_consumer_inventory import aggregate_fact_consumer_impacts
from .layer2_impacted_sources import impacted_layer2_fact_sources
from .registry_candidate import RegistryCandidate
from .registry_producer_signatures import registry_producer_signatures


def compare_registry_fact_consumers(
    bindings: tuple[FactConsumerBinding, ...],
    active: RegistryCandidate,
    candidate: RegistryCandidate,
) -> tuple[ComposedImpactEntry, ...]:
    """Classify staged consumer bindings from both complete Layer-2 candidates.

    Use the exact per-source claim and FactValueContract inventories. A Fusion
    whose own fingerprint stays stable but whose input execution changes is
    included through the candidate dependency delta. This is an entry source
    for the Layer-0 composed impact record, not commit authorization.
    """
    if type(active) is not RegistryCandidate:
        raise TypeError("Fact consumer impact needs an active registry candidate")
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Fact consumer impact needs a staged registry candidate")
    if type(bindings) is not tuple:
        raise TypeError("Fact consumer impact needs an immutable binding inventory")
    return aggregate_fact_consumer_impacts(
        bindings,
        registry_producer_signatures(active),
        registry_producer_signatures(candidate),
        impacted_source_keys=impacted_layer2_fact_sources(active, candidate),
    )
