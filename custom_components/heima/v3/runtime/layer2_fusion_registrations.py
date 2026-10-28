"""Prepare route-variable source ports for staged Layer-2 Fusion rules."""

from ..contracts.fact_sources import FactSourceFingerprint
from .producer_staging import StaticStateClaim
from .registry_candidate import RegistryCandidate
from .state_producers import VariableRouteStateProducerRegistration


def layer2_fusion_registrations(
    candidate: RegistryCandidate,
) -> tuple[VariableRouteStateProducerRegistration, ...]:
    """Keep the evaluated input route dynamic while freezing rule semantics."""
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Fusion registrations need a staged Layer-2 candidate")
    declared = frozenset(candidate.producers.state_claims)
    registrations: list[VariableRouteStateProducerRegistration] = []
    for rule in candidate.fusions.rules:
        claim = StaticStateClaim(rule.produces, rule.where, "layer2.registry")
        if claim not in declared:
            raise ValueError("Staged Fusion lacks its composed state claim")
        fingerprint = candidate.fusions.semantic_fingerprints[rule.fusion_id]
        registrations.append(
            VariableRouteStateProducerRegistration(
                claim,
                FactSourceFingerprint("analyzer", rule.fusion_id, None, "heima", fingerprint, None),
            )
        )
    return tuple(registrations)
