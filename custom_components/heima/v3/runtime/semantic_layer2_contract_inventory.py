"""Freeze exact Layer-2 value contracts for candidate semantic staging."""

from collections.abc import Mapping
from types import MappingProxyType

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .registry_candidate import RegistryCandidate


def semantic_layer2_contract_inventory(
    candidate: RegistryCandidate,
) -> Mapping[tuple[str, Location], FactValueContract]:
    """Return only staged Layer-2 contracts, matched to its exact claims.

    Actuator channel state is a Layer-0 claim and has no Layer-2 value
    contract. A caller cannot silently infer its type from a fact pattern.
    """
    if type(candidate) is not RegistryCandidate:
        raise TypeError("Semantic Layer-2 inventory needs a registry candidate")
    contracts = dict(candidate.fusions.value_contracts)
    claims = {(claim.fact_type, claim.where) for claim in candidate.fusions.producers.state_claims}
    if contracts.keys() != claims:
        raise ValueError("Layer-2 claim and value contract inventories differ")
    for value in contracts.values():
        if type(value) is not FactValueContract:
            raise TypeError("Layer-2 value inventory has a non-contract")
        FactValueContract.__post_init__(value)
    return MappingProxyType(contracts)
