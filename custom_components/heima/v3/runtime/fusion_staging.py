"""Layer-2 Fusion candidate identities and static dependency order."""

from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heappop, heappush
from math import isfinite
from types import MappingProxyType
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import FactTypeClaim, validate_fact_type
from ..contracts.location import Location
from .producer_staging import ComposedFactProducers, StaticStateClaim, compose_fact_producers
from .room_staging import StagedRoomInventory
from .sensor_staging import SensorCandidate
from .zone_staging import StagedZoneInventory


@dataclass(frozen=True, slots=True)
class FactRef:
    fact_type: str
    where: Location
    previous_cycle: bool = False

    def __post_init__(self) -> None:
        validate_fact_type(self.fact_type)
        if type(self.where) is not Location:
            raise TypeError("Fusion input requires a concrete Location")
        Location.__post_init__(self.where)
        if type(self.previous_cycle) is not bool:
            raise TypeError("Fusion temporal input flag must be boolean")


@dataclass(frozen=True, slots=True)
class DirectStrategy:
    pass


@dataclass(frozen=True, slots=True)
class UnanimityStrategy:
    min_available: int


@dataclass(frozen=True, slots=True)
class WeightedQuorumStrategy:
    weights: Mapping[FactRef, float]
    threshold: float = 1.0
    min_available_weight: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.weights, Mapping):
            raise TypeError("Quorum weights require a mapping")
        if not isinstance(self.weights, MappingProxyType):
            object.__setattr__(self, "weights", MappingProxyType(dict(self.weights)))


@dataclass(frozen=True, slots=True)
class PrecedenceStrategy:
    pass


@dataclass(frozen=True, slots=True)
class FormulaStrategy:
    formula_id: str
    configuration: object = None

    def __post_init__(self) -> None:
        if type(self.formula_id) is not str or not self.formula_id:
            raise ValueError("Formula needs a nonempty core id")
        canonical_json_bytes(self.formula_id)


type FusionStrategy = (
    DirectStrategy
    | UnanimityStrategy
    | WeightedQuorumStrategy
    | PrecedenceStrategy
    | FormulaStrategy
)


@dataclass(frozen=True, slots=True)
class FusionRule:
    fusion_id: str
    inputs: tuple[FactRef, ...]
    strategy: FusionStrategy
    produces: str
    where: Location

    def __post_init__(self) -> None:
        if type(self.fusion_id) is not str or not self.fusion_id:
            raise ValueError("Fusion id must be nonempty")
        canonical_json_bytes(self.fusion_id)
        if type(self.inputs) is not tuple or not self.inputs:
            raise ValueError("Fusion needs nonempty immutable inputs")
        for ref in self.inputs:
            if type(ref) is not FactRef:
                raise TypeError("Fusion needs concrete FactRefs")
            ref.__post_init__()
        if len(set(self.inputs)) != len(self.inputs):
            raise ValueError("Fusion has a repeated logical FactRef")
        if type(self.strategy) not in (
            DirectStrategy,
            UnanimityStrategy,
            WeightedQuorumStrategy,
            PrecedenceStrategy,
            FormulaStrategy,
        ):
            raise TypeError("Fusion needs one closed core strategy")
        validate_fact_type(self.produces)
        if type(self.where) is not Location:
            raise TypeError("Fusion output requires a concrete Location")
        Location.__post_init__(self.where)


@dataclass(frozen=True, slots=True, init=False)
class FusionCandidate:
    rules: tuple[FusionRule, ...]
    evaluation_order: tuple[str, ...]
    by_id: Mapping[str, FusionRule]
    producers: ComposedFactProducers

    def __init__(self) -> None:
        raise TypeError("Stage Fusion rules before composition")


def _positive_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    number = cast(int | float, value)
    try:
        return isfinite(float(number)) and number > 0
    except OverflowError:
        return False


def _nonnegative_number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    number = cast(int | float, value)
    try:
        return isfinite(float(number)) and number >= 0
    except OverflowError:
        return False


def _covered_rooms(
    where: Location, rooms: StagedRoomInventory, zones: StagedZoneInventory
) -> frozenset[str]:
    if where.scope == "casa":
        return rooms.room_ids
    if where.scope == "room":
        assert where.room_id is not None
        return frozenset({where.room_id})
    if where.scope == "rooms":
        assert where.room_ids is not None
        return where.room_ids
    assert where.zone_id is not None
    return zones.by_id[where.zone_id].room_ids


def _validate_strategy(
    rule: FusionRule, rooms: StagedRoomInventory, zones: StagedZoneInventory
) -> None:
    strategy = rule.strategy
    if type(strategy) is DirectStrategy:
        if len(rule.inputs) != 1 or rule.where != rule.inputs[0].where:
            raise ValueError("Direct Fusion requires one same-location input")
    elif type(strategy) is UnanimityStrategy:
        if type(strategy.min_available) is not int or not 1 <= strategy.min_available <= len(
            rule.inputs
        ):
            raise ValueError("Unanimity min_available is outside input count")
    elif type(strategy) is WeightedQuorumStrategy:
        WeightedQuorumStrategy.__post_init__(strategy)
        if any(
            ref not in rule.inputs or not _positive_number(weight)
            for ref, weight in strategy.weights.items()
        ):
            raise ValueError("Quorum has an unknown input or invalid weight")
        total = sum(strategy.weights.get(ref, 1.0) for ref in rule.inputs)
        if not isfinite(total):
            raise ValueError("Quorum total configured weight must be finite")
        if not _positive_number(strategy.threshold) or strategy.threshold > total:
            raise ValueError("Quorum threshold is outside configured weight")
        if (
            not _nonnegative_number(strategy.min_available_weight)
            or strategy.min_available_weight > total
        ):
            raise ValueError("Quorum available-weight floor is outside configured weight")
    elif type(strategy) is FormulaStrategy:
        raise ValueError("Formula Fusion requires a registered core formula binding")
    if type(strategy) in (UnanimityStrategy, WeightedQuorumStrategy):
        destination = _covered_rooms(rule.where, rooms, zones)
        for ref in rule.inputs:
            if not _covered_rooms(ref.where, rooms, zones) <= destination:
                raise ValueError("Fusion destination does not cover every input source")


def stage_fusion_candidates(
    rules: tuple[FusionRule, ...],
    *,
    sensors: SensorCandidate,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
) -> FusionCandidate:
    """Resolve non-formula rules and precompute one deterministic DAG order."""
    if type(rules) is not tuple or type(sensors) is not SensorCandidate:
        raise TypeError("Fusion staging requires immutable rules and staged Sensors")
    if type(rooms) is not StagedRoomInventory or type(zones) is not StagedZoneInventory:
        raise TypeError("Fusion staging requires staged Rooms and Zones")
    if zones.rooms is not rooms:
        raise ValueError("Fusion spatial candidate does not share Rooms")
    by_id: dict[str, FusionRule] = {}
    output_by_key: dict[tuple[str, Location], str | None] = {}
    for sensor in sensors.sensors:
        output_by_key[(sensor.fact_type, sensor.where)] = None
    claims: list[StaticStateClaim] = list(sensors.producers.state_claims)
    for rule in rules:
        if type(rule) is not FusionRule:
            raise TypeError("Fusion staging requires concrete rules")
        rule.__post_init__()
        if rule.fusion_id in by_id:
            raise ValueError("Duplicate Fusion id")
        output = (rule.produces, rule.where)
        if output in output_by_key:
            raise ValueError("Duplicate Sensor/Fusion state producer")
        by_id[rule.fusion_id] = rule
        output_by_key[output] = rule.fusion_id
        claims.append(StaticStateClaim(rule.produces, rule.where, "layer2.registry"))
    edges: dict[str, set[str]] = {fusion_id: set() for fusion_id in by_id}
    indegree = {fusion_id: 0 for fusion_id in by_id}
    for rule in rules:
        _validate_strategy(rule, rooms, zones)
        for ref in rule.inputs:
            if ref.previous_cycle:
                raise ValueError("Previous-cycle Fusion needs a registered formula self-memory")
            key = (ref.fact_type, ref.where)
            if key not in output_by_key:
                raise ValueError("Fusion input has no staged state producer")
            producer = output_by_key[key]
            if producer is not None and rule.fusion_id not in edges[producer]:
                edges[producer].add(rule.fusion_id)
                indegree[rule.fusion_id] += 1
    ready: list[str] = []
    for fusion_id, count in indegree.items():
        if count == 0:
            heappush(ready, fusion_id)
    order: list[str] = []
    while ready:
        fusion_id = heappop(ready)
        order.append(fusion_id)
        for dependent in sorted(edges[fusion_id]):
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heappush(ready, dependent)
    if len(order) != len(by_id):
        raise ValueError("Fusion current-cycle dependency graph has a cycle")
    type_claims = tuple(
        FactTypeClaim(fact_type, "layer2.registry", "state")
        for fact_type in sorted({claim.fact_type for claim in claims})
    )
    producers = compose_fact_producers(
        type_claims=type_claims,
        state_claims=tuple(claims),
        room_ids=rooms.room_ids,
        zone_ids=zones.zone_ids,
    )
    result = object.__new__(FusionCandidate)
    object.__setattr__(result, "rules", rules)
    object.__setattr__(result, "evaluation_order", tuple(order))
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "producers", producers)
    return result
