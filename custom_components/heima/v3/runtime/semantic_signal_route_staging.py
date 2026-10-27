"""Freeze the four approved Layer-3 indirect routes to exact Layer-4 consumers."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import Location, ScopeKind

type ClaimParameters = tuple[tuple[str, str], ...]
type SignalTargetKey = tuple[str, ClaimParameters, Location]
_SIGNAL_TYPE = "indirect.semantic_assist.v1"
_APPROVED: Mapping[str, tuple[str, ClaimParameters, str, str]] = MappingProxyType(
    {
        "occupancy.room_present.indirect.v1": (
            "room_occupancy",
            (),
            "present",
            "calibrated_probability",
        ),
        "activity.sleeping.indirect.v1": (
            "activity",
            (("activity_id", "sleeping"),),
            "active",
            "routine_affinity",
        ),
        "activity.relax.indirect.v1": (
            "activity",
            (("activity_id", "relax"),),
            "active",
            "routine_affinity",
        ),
        "activity.working.indirect.v1": (
            "activity",
            (("activity_id", "working"),),
            "active",
            "routine_affinity",
        ),
    }
)


def _parameters(value: ClaimParameters) -> None:
    if type(value) is not tuple:
        raise TypeError("Signal claim parameters need a canonical tuple")
    names: list[str] = []
    for pair in value:
        if type(pair) is not tuple or len(pair) != 2:
            raise TypeError("Signal claim parameter needs an exact pair")
        if any(type(part) is not str or not part for part in pair):
            raise ValueError("Signal claim parameter needs nonempty primitive text")
        canonical_json_bytes(pair)
        names.append(pair[0])
    if names != sorted(set(names)):
        raise ValueError("Signal claim parameters need sorted unique names")


@dataclass(frozen=True, slots=True)
class RegisteredIndirectRoute:
    """Projection of one trusted frozen Layer-3 contract, not an admin binding."""

    contract_id: str
    signal_type: str
    resolver_kind_id: str
    claim_parameters: ClaimParameters
    legal_scopes: frozenset[ScopeKind]
    positive_assertion: str
    confidence_kind: str
    contract_version: int = 1

    def __post_init__(self) -> None:
        for value in (
            self.contract_id,
            self.signal_type,
            self.resolver_kind_id,
            self.positive_assertion,
            self.confidence_kind,
        ):
            if type(value) is not str or not value:
                raise ValueError("Signal route identifiers require nonempty primitive text")
            canonical_json_bytes(value)
        if type(self.contract_version) is not int or self.contract_version < 1:
            raise ValueError("Signal contract version must be a positive integer")
        _parameters(self.claim_parameters)
        if type(self.legal_scopes) is not frozenset:
            raise TypeError("Signal route scopes need an immutable set")


@dataclass(frozen=True, slots=True)
class StagedSignalConsumer:
    resolver_id: str
    resolver_kind_id: str
    claim_parameters: ClaimParameters
    scope: Location

    def __post_init__(self) -> None:
        if type(self.resolver_id) is not str or not self.resolver_id:
            raise ValueError("Signal consumer needs a nonempty resolver id")
        canonical_json_bytes(self.resolver_id)
        if type(self.resolver_kind_id) is not str or not self.resolver_kind_id:
            raise ValueError("Signal consumer needs a nonempty kind id")
        canonical_json_bytes(self.resolver_kind_id)
        _parameters(self.claim_parameters)
        if type(self.scope) is not Location:
            raise TypeError("Signal consumer needs an exact Location")


@dataclass(frozen=True, slots=True)
class ExactSignalRoute:
    contract_id: str
    resolver_id: str
    contract_version: int


@dataclass(frozen=True, slots=True, init=False)
class StagedSemanticSignalRoutes:
    by_target: Mapping[SignalTargetKey, ExactSignalRoute]

    def __init__(self) -> None:
        raise TypeError("Stage semantic signal routes")


def stage_semantic_signal_routes(
    contracts: tuple[RegisteredIndirectRoute, ...],
    consumers: tuple[StagedSignalConsumer, ...],
) -> StagedSemanticSignalRoutes:
    """Resolve approved contract identity to one exact staged consumer in O(1)."""
    if type(contracts) is not tuple or type(consumers) is not tuple:
        raise TypeError("Signal route staging needs immutable snapshots")
    by_kind: dict[tuple[str, ClaimParameters], RegisteredIndirectRoute] = {}
    seen_contract_ids: set[str] = set()
    for contract in contracts:
        if type(contract) is not RegisteredIndirectRoute:
            raise TypeError("Signal registry contains a non-contract route")
        if contract.contract_id in seen_contract_ids:
            raise ValueError("Duplicate signal contract")
        seen_contract_ids.add(contract.contract_id)
        approved = _APPROVED.get(contract.contract_id)
        if (
            contract.signal_type != _SIGNAL_TYPE
            or approved is None
            or (
                contract.resolver_kind_id,
                contract.claim_parameters,
                contract.positive_assertion,
                contract.confidence_kind,
            )
            != approved
            or contract.legal_scopes != frozenset(("room",))
        ):
            raise ValueError("Signal contract route is unapproved")
        key = (contract.resolver_kind_id, contract.claim_parameters)
        if key in by_kind:
            raise ValueError("Two contracts route to one semantic claim parameter set")
        by_kind[key] = contract

    routes: dict[SignalTargetKey, ExactSignalRoute] = {}
    for consumer in consumers:
        if type(consumer) is not StagedSignalConsumer:
            raise TypeError("Signal consumers contain a non-consumer")
        candidate_contract = by_kind.get((consumer.resolver_kind_id, consumer.claim_parameters))
        if candidate_contract is None:
            raise ValueError("Signal consumer has no approved registered contract route")
        if consumer.scope.scope not in candidate_contract.legal_scopes:
            raise ValueError("Signal consumer scope is not authorized")
        target_key = (consumer.resolver_kind_id, consumer.claim_parameters, consumer.scope)
        if target_key in routes:
            raise ValueError("Duplicate exact signal target")
        routes[target_key] = ExactSignalRoute(
            candidate_contract.contract_id,
            consumer.resolver_id,
            candidate_contract.contract_version,
        )
    result = object.__new__(StagedSemanticSignalRoutes)
    object.__setattr__(result, "by_target", MappingProxyType(routes))
    return result
