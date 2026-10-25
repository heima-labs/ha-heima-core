"""Exact staged Fusion sources whose execution changed through Layer-2 inputs."""

from ..contracts.location import Location
from .registry_candidate import RegistryCandidate
from .registry_impact import compare_layer2_candidates


def impacted_layer2_fact_sources(
    active: RegistryCandidate,
    candidate: RegistryCandidate,
) -> frozenset[tuple[str, Location]]:
    """Expose affected Fusion claims without changing producer signatures."""
    if type(active) is not RegistryCandidate or type(candidate) is not RegistryCandidate:
        raise TypeError("Impacted sources need active and candidate Layer-2 registries")
    delta = compare_layer2_candidates(active, candidate)
    return frozenset(
        (rule.produces, rule.where)
        for rule in candidate.fusions.rules
        if rule.fusion_id in delta.impacted_fusions
    )
