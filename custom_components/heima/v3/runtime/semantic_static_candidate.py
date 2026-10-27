"""Compose the staged initial Layer-4 claim graph and indirect routes."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.fact_value_contract import FactValueContract
from .producer_staging import StaticStateClaim
from .registry_candidate import RegistryCandidate
from .semantic_activity_definition_staging import stage_activity_definitions
from .semantic_casa_definition_staging import (
    SemanticResolverDefinition,
    stage_casa_semantic_definitions,
)
from .semantic_dag_staging import (
    SemanticClaimKey,
    StagedSemanticDAG,
    stage_semantic_dag,
)
from .semantic_layer2_contract_inventory import semantic_layer2_contract_inventory
from .semantic_room_definition_staging import stage_room_occupancy_definitions
from .semantic_signal_route_staging import (
    RegisteredIndirectRoute,
    StagedSemanticSignalRoutes,
    StagedSignalConsumer,
    stage_semantic_signal_routes,
)
from .semantic_transition_event_declarations import StagedCasaTransitionAdapter

_CASA_KINDS = frozenset(("casa_occupancy", "presence", "occupied_without_residents"))


@dataclass(frozen=True, slots=True, init=False)
class StagedSemanticStaticCandidate:
    dag: StagedSemanticDAG
    state_claims: tuple[StaticStateClaim, ...]
    value_contracts: Mapping[SemanticClaimKey, FactValueContract]
    signal_routes: StagedSemanticSignalRoutes
    transition_adapters: tuple[StagedCasaTransitionAdapter, ...]

    def __init__(self) -> None:
        raise TypeError("Stage a semantic static candidate")


def stage_semantic_static_candidate(
    layer2: RegistryCandidate,
    definitions: tuple[SemanticResolverDefinition, ...],
    *,
    core_versions: Mapping[str, int],
    indirect_contracts: tuple[RegisteredIndirectRoute, ...],
) -> StagedSemanticStaticCandidate:
    """Compose exact state claims, typed DAG and optional approved routes.

    This candidate has no runtime evaluator or activation authority. It
    validates only definitions supported by the current fixed stagers.
    """
    if type(layer2) is not RegistryCandidate:
        raise TypeError("Semantic staging needs a registry candidate")
    if type(definitions) is not tuple or type(indirect_contracts) is not tuple:
        raise TypeError(
            "Semantic staging needs immutable definition and contract snapshots"
        )
    # Validate the full signal registry even when it routes to no enabled claim.
    stage_semantic_signal_routes(indirect_contracts, ())
    casa: list[SemanticResolverDefinition] = []
    room: list[SemanticResolverDefinition] = []
    activities: list[SemanticResolverDefinition] = []
    seen_ids: set[str] = set()
    for definition in definitions:
        if type(definition) is not SemanticResolverDefinition:
            raise TypeError("Semantic candidate contains a non-definition")
        if definition.resolver_id in seen_ids:
            raise ValueError("Duplicate resolver id")
        seen_ids.add(definition.resolver_id)
        kind = definition.resolver_kind_id
        if kind in _CASA_KINDS:
            casa.append(definition)
        elif kind == "room_occupancy":
            room.append(definition)
        elif kind == "activity":
            activities.append(definition)
        else:
            raise ValueError("Unknown semantic resolver kind")

    layer2_contracts = semantic_layer2_contract_inventory(layer2)
    staged_casa = stage_casa_semantic_definitions(
        tuple(casa),
        core_versions=core_versions,
        layer2_value_contracts=layer2_contracts,
    )
    staged_room = stage_room_occupancy_definitions(
        tuple(room),
        core_versions=core_versions,
        layer2_value_contracts=layer2_contracts,
        registered_room_ids=layer2.rooms.room_ids,
    )
    semantic_contracts = dict(staged_casa.value_contracts)
    for key, contract in staged_room.value_contracts.items():
        if key in semantic_contracts:
            raise ValueError("Duplicate semantic output claim")
        semantic_contracts[key] = contract
    staged_activity = stage_activity_definitions(
        tuple(activities),
        core_versions=core_versions,
        layer2_value_contracts=layer2_contracts,
        semantic_value_contracts=MappingProxyType(semantic_contracts),
        registered_room_ids=layer2.rooms.room_ids,
    )
    for key, contract in staged_activity.value_contracts.items():
        if key in semantic_contracts:
            raise ValueError("Duplicate semantic output claim")
        semantic_contracts[key] = contract

    nodes = (
        staged_casa.dag.ordered_nodes
        + staged_room.dag.ordered_nodes
        + staged_activity.nodes
    )
    dag = stage_semantic_dag(nodes)
    installed_keys = {
        (contract.resolver_kind_id, contract.claim_parameters)
        for contract in indirect_contracts
    }
    potential_consumers = [
        StagedSignalConsumer(node.resolver_id, "room_occupancy", (), node.output.where)
        for node in staged_room.dag.ordered_nodes
    ] + list(staged_activity.signal_consumers)
    consumers = tuple(
        consumer
        for consumer in potential_consumers
        if (consumer.resolver_kind_id, consumer.claim_parameters) in installed_keys
    )
    routes = stage_semantic_signal_routes(indirect_contracts, consumers)

    result = object.__new__(StagedSemanticStaticCandidate)
    object.__setattr__(result, "dag", dag)
    object.__setattr__(
        result, "state_claims", tuple(node.output for node in dag.ordered_nodes)
    )
    object.__setattr__(result, "value_contracts", MappingProxyType(semantic_contracts))
    object.__setattr__(result, "signal_routes", routes)
    object.__setattr__(result, "transition_adapters", staged_casa.transition_adapters)
    return result
