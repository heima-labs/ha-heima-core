"""Stage the three fixed, signal-free casa semantic resolver definitions."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import validate_fact_type
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from .producer_staging import StaticStateClaim
from .semantic_dag_staging import (
    SemanticClaimKey,
    SemanticDAGNode,
    StagedSemanticDAG,
    stage_semantic_dag,
)
from .semantic_transition_event_declarations import StagedCasaTransitionAdapter

type InputOrigin = Literal["layer2", "semantic"]
_CASA = Location("casa")
_BOOL = FactValueContract("boolean")
_OCC = FactValueContract("categorical", ("absent", "present"))
_PRES = FactValueContract("categorical", ("away", "home"))
_OWNER = "layer4.semantic_resolver"
_OUTPUTS = {
    "casa_occupancy": ("occupancy", _OCC),
    "presence": ("presence", _PRES),
    "occupied_without_residents": ("occupied_without_residents", _BOOL),
}
_INPUTS: dict[str, tuple[tuple[str, InputOrigin, str, FactValueContract], ...]] = {
    "casa_occupancy": (("physical", "layer2", "occupancy.physical", _BOOL),),
    "presence": (("household", "layer2", "presence.household", _BOOL),),
    "occupied_without_residents": (
        ("occupancy", "semantic", "occupancy", _OCC),
        ("presence", "semantic", "presence", _PRES),
    ),
}


@dataclass(frozen=True, slots=True)
class SemanticInputBinding:
    slot_id: str
    origin: InputOrigin
    fact_type: str
    where: Location
    previous_cycle: bool = False

    def __post_init__(self) -> None:
        if type(self.slot_id) is not str or not self.slot_id:
            raise ValueError("Semantic input slot id must be nonempty text")
        canonical_json_bytes(self.slot_id)
        if self.origin not in ("layer2", "semantic"):
            raise ValueError("Unknown semantic input origin")
        validate_fact_type(self.fact_type)
        if type(self.where) is not Location:
            raise TypeError("Semantic binding needs an exact Location")
        if type(self.previous_cycle) is not bool:
            raise TypeError("Semantic previous-cycle selection must be boolean")


@dataclass(frozen=True, slots=True)
class SemanticResolverDefinition:
    resolver_id: str
    resolver_kind_id: str
    scope: Location
    claim_parameters: tuple[tuple[str, str], ...]
    input_bindings: tuple[SemanticInputBinding, ...]
    parameters: tuple[object, ...]
    enabled: bool

    def __post_init__(self) -> None:
        if type(self.resolver_id) is not str or not self.resolver_id:
            raise ValueError("Semantic resolver id must be nonempty text")
        canonical_json_bytes(self.resolver_id)
        if type(self.resolver_kind_id) is not str or not self.resolver_kind_id:
            raise ValueError("Semantic resolver kind id must be nonempty text")
        canonical_json_bytes(self.resolver_kind_id)
        if type(self.scope) is not Location:
            raise TypeError("Semantic definition needs an explicit Location")
        if type(self.claim_parameters) is not tuple or type(self.parameters) is not tuple:
            raise TypeError("Semantic parameters need immutable tuples")
        if type(self.input_bindings) is not tuple or any(
            type(binding) is not SemanticInputBinding for binding in self.input_bindings
        ):
            raise TypeError("Semantic input bindings need an immutable typed tuple")
        if type(self.enabled) is not bool:
            raise TypeError("Semantic enabled flag must be boolean")


@dataclass(frozen=True, slots=True, init=False)
class StagedCasaSemanticDefinitions:
    dag: StagedSemanticDAG
    state_claims: tuple[StaticStateClaim, ...]
    value_contracts: Mapping[SemanticClaimKey, FactValueContract]
    transition_adapters: tuple[StagedCasaTransitionAdapter, ...]

    def __init__(self) -> None:
        raise TypeError("Stage casa semantic definitions")


def stage_casa_semantic_definitions(
    definitions: tuple[SemanticResolverDefinition, ...],
    *,
    core_versions: Mapping[str, int],
    layer2_value_contracts: Mapping[SemanticClaimKey, FactValueContract],
) -> StagedCasaSemanticDefinitions:
    """Resolve fixed casa claims against the frozen core and candidate Layer-2 types.

    This does not activate a generation or validate signal/availability contracts.
    The trusted core registry supplies versions; no concrete version is invented here.
    """
    if type(definitions) is not tuple:
        raise TypeError("Semantic definitions need an immutable tuple")
    if not isinstance(core_versions, Mapping) or not isinstance(layer2_value_contracts, Mapping):
        raise TypeError("Semantic staging needs core versions and Layer-2 contracts")
    seen_ids: set[str] = set()
    outputs: dict[SemanticClaimKey, tuple[str, FactValueContract]] = {}
    enabled: list[SemanticResolverDefinition] = []
    for definition in definitions:
        if type(definition) is not SemanticResolverDefinition:
            raise TypeError("Semantic candidate contains a non-definition")
        if definition.resolver_id in seen_ids:
            raise ValueError("Duplicate resolver id")
        seen_ids.add(definition.resolver_id)
        output = _OUTPUTS.get(definition.resolver_kind_id)
        if output is None:
            raise ValueError("Unknown casa semantic resolver kind")
        version = core_versions.get(definition.resolver_kind_id)
        if type(version) is not int or version < 1:
            raise ValueError("Semantic resolver kind/version is not registered")
        if definition.scope != _CASA:
            raise ValueError("Casa semantic resolver has illegal scope")
        if definition.claim_parameters:
            raise ValueError("Casa semantic resolver has unknown claim parameters")
        if definition.parameters:
            raise ValueError("Casa semantic resolver has unknown parameters")
        if any(binding.previous_cycle for binding in definition.input_bindings):
            raise ValueError("Casa semantic resolver has no previous-cycle input slot")
        if not definition.enabled:
            continue
        key = (output[0], _CASA)
        if key in outputs:
            raise ValueError("Duplicate semantic output claim")
        outputs[key] = (definition.resolver_id, output[1])
        enabled.append(definition)

    nodes: list[SemanticDAGNode] = []
    for definition in enabled:
        expected = _INPUTS[definition.resolver_kind_id]
        actual = definition.input_bindings
        if len(actual) != len(expected):
            raise ValueError("Semantic resolver input binding count does not match core schema")
        upstream: list[SemanticClaimKey] = []
        for binding, (slot_id, origin, fact_type, value_contract) in zip(
            actual, expected, strict=True
        ):
            if (binding.slot_id, binding.origin, binding.fact_type, binding.where) != (
                slot_id,
                origin,
                fact_type,
                _CASA,
            ):
                raise ValueError("Semantic resolver input binding differs from core schema")
            key = (binding.fact_type, binding.where)
            if origin == "layer2":
                actual_contract = layer2_value_contracts.get(key)
                if actual_contract is None:
                    raise ValueError("Semantic input has no staged Layer-2 state claim")
            else:
                producer = outputs.get(key)
                if producer is None:
                    raise ValueError("Semantic input has no staged semantic output claim")
                actual_contract = producer[1]
                upstream.append(key)
            if actual_contract != value_contract:
                raise ValueError("Semantic input value contract disagrees with core schema")
        output_type = _OUTPUTS[definition.resolver_kind_id][0]
        nodes.append(
            SemanticDAGNode(
                definition.resolver_id,
                StaticStateClaim(output_type, _CASA, _OWNER),
                tuple(upstream),
            )
        )

    dag = stage_semantic_dag(tuple(nodes))
    states = tuple(node.output for node in dag.ordered_nodes)
    contracts = MappingProxyType({key: contract for key, (_, contract) in outputs.items()})
    definition_kind = {item.resolver_id: item.resolver_kind_id for item in enabled}
    adapters = tuple(
        StagedCasaTransitionAdapter(node.output, definition_kind[node.resolver_id])
        for node in dag.ordered_nodes
        if definition_kind[node.resolver_id] in ("casa_occupancy", "presence")
    )
    result = object.__new__(StagedCasaSemanticDefinitions)
    object.__setattr__(result, "dag", dag)
    object.__setattr__(result, "state_claims", states)
    object.__setattr__(result, "value_contracts", contracts)
    object.__setattr__(result, "transition_adapters", adapters)
    return result
