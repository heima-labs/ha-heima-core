"""Order already resolved Layer-4 state claims by exact same-cycle dependencies."""

from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heappop, heappush
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import validate_fact_type
from ..contracts.location import Location
from .producer_staging import StaticStateClaim

type SemanticClaimKey = tuple[str, Location]


@dataclass(frozen=True, slots=True)
class SemanticDAGNode:
    """One previously validated definition's state output and semantic inputs.

    Lower Layer-2 inputs and declared previous-cycle inputs are outside this
    same-cycle edge set; their binding validation precedes DAG staging.
    """

    resolver_id: str
    output: StaticStateClaim
    same_cycle_upstream_claims: tuple[SemanticClaimKey, ...]

    def __post_init__(self) -> None:
        if type(self.resolver_id) is not str or not self.resolver_id:
            raise ValueError("Semantic resolver id must be nonempty text")
        canonical_json_bytes(self.resolver_id)
        if type(self.output) is not StaticStateClaim:
            raise TypeError("Semantic DAG output requires a staged state claim")
        if type(self.same_cycle_upstream_claims) is not tuple:
            raise TypeError("Semantic DAG inputs require an immutable tuple")
        for key in self.same_cycle_upstream_claims:
            if type(key) is not tuple or len(key) != 2:
                raise TypeError("Semantic DAG input requires an exact claim key")
            validate_fact_type(key[0])
            if type(key[1]) is not Location:
                raise TypeError("Semantic DAG input requires a concrete Location")


@dataclass(frozen=True, slots=True, init=False)
class StagedSemanticDAG:
    ordered_nodes: tuple[SemanticDAGNode, ...]
    producer_by_claim: Mapping[SemanticClaimKey, str]

    def __init__(self) -> None:
        raise TypeError("Stage the semantic DAG from resolved definitions")


def stage_semantic_dag(nodes: tuple[SemanticDAGNode, ...]) -> StagedSemanticDAG:
    """Reject absent/duplicate exact claims and cycles; tie-break by resolver id."""
    if type(nodes) is not tuple:
        raise TypeError("Semantic DAG candidate requires an immutable tuple")
    by_id: dict[str, SemanticDAGNode] = {}
    producer_by_claim: dict[SemanticClaimKey, str] = {}
    for node in nodes:
        if type(node) is not SemanticDAGNode:
            raise TypeError("Semantic DAG candidate contains a non-node")
        if node.resolver_id in by_id:
            raise ValueError("Duplicate resolver id")
        key = (node.output.fact_type, node.output.where)
        if key in producer_by_claim:
            raise ValueError("Duplicate semantic output claim")
        by_id[node.resolver_id] = node
        producer_by_claim[key] = node.resolver_id

    outgoing: dict[str, set[str]] = {resolver_id: set() for resolver_id in by_id}
    indegree = dict.fromkeys(by_id, 0)
    for node in nodes:
        seen_inputs: set[SemanticClaimKey] = set()
        for key in node.same_cycle_upstream_claims:
            if key in seen_inputs:
                raise ValueError("Duplicate upstream semantic claim binding")
            seen_inputs.add(key)
            producer = producer_by_claim.get(key)
            if producer is None:
                raise ValueError("Semantic input has no staged semantic output claim")
            outgoing[producer].add(node.resolver_id)
            indegree[node.resolver_id] += 1

    ready: list[str] = []
    for resolver_id, count in indegree.items():
        if count == 0:
            heappush(ready, resolver_id)
    order: list[SemanticDAGNode] = []
    while ready:
        resolver_id = heappop(ready)
        order.append(by_id[resolver_id])
        for dependent in sorted(outgoing[resolver_id]):
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heappush(ready, dependent)
    if len(order) != len(nodes):
        raise ValueError("Semantic same-cycle dependency graph has a cycle")

    result = object.__new__(StagedSemanticDAG)
    object.__setattr__(result, "ordered_nodes", tuple(order))
    object.__setattr__(result, "producer_by_claim", MappingProxyType(producer_by_claim))
    return result
