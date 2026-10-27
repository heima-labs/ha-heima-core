"""Stage the four initial room activity claim and input shapes."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.fact_value_contract import FactValueContract
from .producer_staging import StaticStateClaim
from .semantic_casa_definition_staging import SemanticInputBinding, SemanticResolverDefinition
from .semantic_dag_staging import SemanticClaimKey, SemanticDAGNode
from .semantic_signal_route_staging import StagedSignalConsumer

_BOOL = FactValueContract("boolean")
_OCC = FactValueContract("categorical", ("absent", "present"))
_ACTIVE = FactValueContract("categorical", ("active",))
_PROFILES = frozenset(("cooking", "sleeping", "relax", "working"))
_SIGNAL_PROFILES = frozenset(("sleeping", "relax", "working"))
_OWNER = "layer4.semantic_resolver"
_COOKING_PREFIX = "appliance.cooking_heat_source_active."


@dataclass(frozen=True, slots=True, init=False)
class StagedActivityDefinitions:
    """Validated nodes awaiting room-occupancy and optional signal composition.

    `signal_consumers` are potential exact targets. The composer passes one
    to route staging only when its optional Layer-3 contract is installed;
    sleeping with a direct anchor remains valid without that contract.
    """

    nodes: tuple[SemanticDAGNode, ...]
    state_claims: tuple[StaticStateClaim, ...]
    value_contracts: Mapping[SemanticClaimKey, FactValueContract]
    signal_consumers: tuple[StagedSignalConsumer, ...]

    def __init__(self) -> None:
        raise TypeError("Stage activity definitions")


def stage_activity_definitions(
    definitions: tuple[SemanticResolverDefinition, ...],
    *,
    core_versions: Mapping[str, int],
    layer2_value_contracts: Mapping[SemanticClaimKey, FactValueContract],
    semantic_value_contracts: Mapping[SemanticClaimKey, FactValueContract],
    registered_room_ids: frozenset[str],
) -> StagedActivityDefinitions:
    """Validate initial profile schemas against exact candidate claim contracts.

    The indirect routes, evaluator and complete semantic DAG are separate
    stages. Each cooking heat-source anchor binds one exact CA4-160 suffixed
    Layer-2 fact; the lower producer inventory validates its stable id.
    """
    if type(definitions) is not tuple:
        raise TypeError("Activity definitions need an immutable tuple")
    if (
        not isinstance(core_versions, Mapping)
        or not isinstance(layer2_value_contracts, Mapping)
        or not isinstance(semantic_value_contracts, Mapping)
    ):
        raise TypeError("Activity staging needs core and state-contract inventories")
    if type(registered_room_ids) is not frozenset or any(
        type(room_id) is not str or not room_id for room_id in registered_room_ids
    ):
        raise TypeError("Activity staging needs registered room ids")

    seen_ids: set[str] = set()
    seen_claims: set[SemanticClaimKey] = set()
    nodes: list[SemanticDAGNode] = []
    consumers: list[StagedSignalConsumer] = []
    for definition in definitions:
        if type(definition) is not SemanticResolverDefinition:
            raise TypeError("Activity candidate contains a non-definition")
        if definition.resolver_id in seen_ids:
            raise ValueError("Duplicate resolver id")
        seen_ids.add(definition.resolver_id)
        if definition.resolver_kind_id != "activity":
            raise ValueError("Unknown activity resolver kind")
        version = core_versions.get("activity")
        if type(version) is not int or version < 1:
            raise ValueError("Activity resolver kind/version is not registered")
        where = definition.scope
        if where.scope != "room":
            raise ValueError("Activity resolver needs room scope")
        if where.room_id not in registered_room_ids:
            raise ValueError("Activity resolver has no registered room")
        if (
            len(definition.claim_parameters) != 1
            or definition.claim_parameters[0][0] != "activity_id"
        ):
            raise ValueError("Activity claim parameters differ from core schema")
        profile = definition.claim_parameters[0][1]
        if profile not in _PROFILES:
            raise ValueError("Unknown activity profile")
        if definition.parameters:
            raise ValueError("Activity has unknown parameters")
        if any(binding.previous_cycle for binding in definition.input_bindings):
            raise ValueError("Activity has no previous-cycle input slot")
        if not definition.enabled:
            continue
        key = (f"activity.{profile}", where)
        if key in seen_claims:
            raise ValueError("Duplicate semantic output claim")
        seen_claims.add(key)
        bindings = definition.input_bindings
        if profile == "cooking":
            if not bindings:
                raise ValueError("Cooking requires a heat source binding")
            seen_anchors: set[str] = set()
            seen_slots: set[str] = set()
            for binding in bindings:
                fact_type = binding.fact_type
                if not fact_type.startswith(_COOKING_PREFIX) or len(fact_type.split(".")) != 3:
                    raise ValueError("Cooking anchor needs a suffixed heat source family fact")
                if binding.origin != "layer2":
                    raise ValueError("Cooking anchor must bind a Layer-2 fact")
                if binding.where != where:
                    raise ValueError("Activity input must use the same room")
                if fact_type in seen_anchors or binding.slot_id in seen_slots:
                    raise ValueError("Duplicate cooking anchor binding")
                seen_anchors.add(fact_type)
                seen_slots.add(binding.slot_id)
                actual = layer2_value_contracts.get((fact_type, where))
                if actual is None:
                    raise ValueError("Activity input has no staged state claim")
                if actual != _BOOL:
                    raise ValueError("Activity input value contract disagrees with core schema")
            upstream: tuple[SemanticClaimKey, ...] = ()
        else:
            if not bindings:
                raise ValueError("Activity requires same-room occupancy binding")
            _require_binding(
                bindings[0],
                "occupancy",
                "semantic",
                "occupancy",
                where,
                semantic_value_contracts,
                _OCC,
            )
            upstream = (("occupancy", where),)
            if profile == "sleeping" and len(bindings) == 2:
                _require_binding(
                    bindings[1],
                    "sleep_session",
                    "layer2",
                    "sleep.session_active",
                    where,
                    layer2_value_contracts,
                    _BOOL,
                )
            elif len(bindings) != 1:
                raise ValueError("Activity has an undeclared input binding")
        nodes.append(
            SemanticDAGNode(
                definition.resolver_id,
                StaticStateClaim(key[0], where, _OWNER),
                upstream,
            )
        )
        if profile in _SIGNAL_PROFILES:
            consumers.append(
                StagedSignalConsumer(
                    definition.resolver_id, "activity", definition.claim_parameters, where
                )
            )

    ordered = tuple(sorted(nodes, key=lambda item: item.resolver_id))
    consumers.sort(key=lambda item: item.resolver_id)
    result = object.__new__(StagedActivityDefinitions)
    object.__setattr__(result, "nodes", ordered)
    object.__setattr__(result, "state_claims", tuple(node.output for node in ordered))
    object.__setattr__(
        result,
        "value_contracts",
        MappingProxyType({(node.output.fact_type, node.output.where): _ACTIVE for node in ordered}),
    )
    object.__setattr__(result, "signal_consumers", tuple(consumers))
    return result


def _require_binding(
    binding: SemanticInputBinding,
    slot_id: str,
    origin: str,
    fact_type: str,
    where: object,
    contracts: Mapping[SemanticClaimKey, FactValueContract],
    expected: FactValueContract,
) -> None:
    if (binding.slot_id, binding.origin, binding.fact_type, binding.where) != (
        slot_id,
        origin,
        fact_type,
        where,
    ):
        if binding.where != where:
            raise ValueError("Activity input must use the same room")
        raise ValueError("Activity input binding differs from core schema")
    actual = contracts.get((fact_type, binding.where))
    if actual is None:
        raise ValueError("Activity input has no staged state claim")
    if actual != expected:
        raise ValueError("Activity input value contract disagrees with core schema")
