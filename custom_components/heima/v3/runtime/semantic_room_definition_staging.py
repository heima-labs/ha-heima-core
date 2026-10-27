"""Stage exact physical room-occupancy semantic resolver definitions."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.fact_value_contract import FactValueContract
from .producer_staging import StaticStateClaim
from .semantic_casa_definition_staging import SemanticResolverDefinition
from .semantic_dag_staging import (
    SemanticClaimKey,
    SemanticDAGNode,
    StagedSemanticDAG,
    stage_semantic_dag,
)

_BOOL = FactValueContract("boolean")
_OCC = FactValueContract("categorical", ("absent", "present"))
_KIND = "room_occupancy"
_OWNER = "layer4.semantic_resolver"


@dataclass(frozen=True, slots=True, init=False)
class StagedRoomOccupancyDefinitions:
    dag: StagedSemanticDAG
    state_claims: tuple[StaticStateClaim, ...]
    value_contracts: Mapping[SemanticClaimKey, FactValueContract]

    def __init__(self) -> None:
        raise TypeError("Stage room occupancy definitions")


def stage_room_occupancy_definitions(
    definitions: tuple[SemanticResolverDefinition, ...],
    *,
    core_versions: Mapping[str, int],
    layer2_value_contracts: Mapping[SemanticClaimKey, FactValueContract],
    registered_room_ids: frozenset[str],
) -> StagedRoomOccupancyDefinitions:
    """Validate fixed room claims against a candidate Layer-2 inventory.

    Optional indirect signals are staged separately by exact contract routes.
    This step neither activates a semantic generation nor reads runtime facts.
    """
    if type(definitions) is not tuple:
        raise TypeError("Semantic definitions need an immutable tuple")
    if not isinstance(core_versions, Mapping) or not isinstance(layer2_value_contracts, Mapping):
        raise TypeError("Room semantic staging needs core and Layer-2 inventories")
    if type(registered_room_ids) is not frozenset or any(
        type(room_id) is not str or not room_id for room_id in registered_room_ids
    ):
        raise TypeError("Room semantic staging needs registered room ids")

    seen_ids: set[str] = set()
    seen_outputs: set[SemanticClaimKey] = set()
    nodes: list[SemanticDAGNode] = []
    for definition in definitions:
        if type(definition) is not SemanticResolverDefinition:
            raise TypeError("Room semantic candidate contains a non-definition")
        if definition.resolver_id in seen_ids:
            raise ValueError("Duplicate resolver id")
        seen_ids.add(definition.resolver_id)
        if definition.resolver_kind_id != _KIND:
            raise ValueError("Unknown room semantic resolver kind")
        version = core_versions.get(_KIND)
        if type(version) is not int or version < 1:
            raise ValueError("Room semantic resolver kind/version is not registered")
        where = definition.scope
        if where.scope != "room":
            raise ValueError("Room occupancy resolver needs room scope")
        if where.room_id not in registered_room_ids:
            raise ValueError("Room occupancy resolver has no registered room")
        if definition.claim_parameters:
            raise ValueError("Room occupancy has unknown claim parameters")
        if definition.parameters:
            raise ValueError("Room occupancy has unknown parameters")
        if any(binding.previous_cycle for binding in definition.input_bindings):
            raise ValueError("Room occupancy has no previous-cycle input slot")
        if not definition.enabled:
            continue
        key = ("occupancy", where)
        if key in seen_outputs:
            raise ValueError("Duplicate semantic output claim")
        seen_outputs.add(key)
        if len(definition.input_bindings) != 1:
            raise ValueError("Room occupancy input binding count differs from core schema")
        binding = definition.input_bindings[0]
        if (binding.slot_id, binding.origin, binding.fact_type, binding.where) != (
            "physical",
            "layer2",
            "occupancy.physical",
            where,
        ):
            raise ValueError("Room occupancy input binding differs from core schema")
        actual_contract = layer2_value_contracts.get(("occupancy.physical", where))
        if actual_contract is None:
            raise ValueError("Room occupancy input has no staged Layer-2 state claim")
        if actual_contract != _BOOL:
            raise ValueError("Room occupancy input value contract disagrees with core schema")
        nodes.append(
            SemanticDAGNode(
                definition.resolver_id,
                StaticStateClaim("occupancy", where, _OWNER),
                (),
            )
        )

    dag = stage_semantic_dag(tuple(nodes))
    result = object.__new__(StagedRoomOccupancyDefinitions)
    object.__setattr__(result, "dag", dag)
    object.__setattr__(result, "state_claims", tuple(node.output for node in dag.ordered_nodes))
    object.__setattr__(
        result,
        "value_contracts",
        MappingProxyType(
            {(node.output.fact_type, node.output.where): _OCC for node in dag.ordered_nodes}
        ),
    )
    return result
