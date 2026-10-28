"""Layer-2 Fusion candidate identities and static dependency order."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from heapq import heappop, heappush
from math import isfinite
from types import MappingProxyType
from typing import TYPE_CHECKING, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_types import FactTypeClaim, validate_fact_type
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.location import Location
from ..contracts.timing import Window
from .cooking_heat_source_staging import validate_cooking_heat_source_contract
from .formula_registry import (
    CoreFormulaRegistry,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
    freeze_formula_configuration,
)
from .formula_topology_view import freeze_formula_topology
from .producer_staging import (
    ComposedFactProducers,
    StaticStateClaim,
    compose_fact_producers,
)
from .room_staging import StagedRoomInventory
from .sensor_staging import SensorCandidate
from .topology_staging import StagedTopology
from .zone_staging import StagedZoneInventory

if TYPE_CHECKING:
    from .person_producers import PersonProducerPlan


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
        object.__setattr__(self, "configuration", freeze_formula_configuration(self.configuration))


type FusionStrategy = (
    DirectStrategy
    | UnanimityStrategy
    | WeightedQuorumStrategy
    | PrecedenceStrategy
    | FormulaStrategy
)


@dataclass(frozen=True, slots=True)
class Stability:
    to_true: Window | None = None
    to_false: Window | None = None
    unavailable_grace: Window | None = None

    def __post_init__(self) -> None:
        for value in (self.to_true, self.to_false, self.unavailable_grace):
            if value is not None:
                if type(value) is not Window:
                    raise TypeError("Fusion stability needs positive Windows")
                Window.__post_init__(value)


@dataclass(frozen=True, slots=True)
class FusionRule:
    fusion_id: str
    inputs: tuple[FactRef, ...]
    strategy: FusionStrategy
    produces: str
    where: Location
    stability: Window | Stability | None = None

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
        if self.stability is not None:
            if type(self.stability) is Window:
                Window.__post_init__(self.stability)
            elif type(self.stability) is Stability:
                Stability.__post_init__(self.stability)
                if type(self.strategy) not in (
                    UnanimityStrategy,
                    WeightedQuorumStrategy,
                    FormulaStrategy,
                ):
                    raise ValueError("Directional Stability requires a boolean strategy")
            else:
                raise TypeError("Fusion stability requires a Window or Stability")


@dataclass(frozen=True, slots=True)
class StabilityPathSummary:
    to_true_delay: Window | None
    to_true_path: tuple[str, ...]
    to_false_delay: Window | None
    to_false_path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StagedFormulaPlan:
    formula_id: str
    implementation_version: str
    configuration_json: bytes
    binding: ResolvedFormulaPlan


@dataclass(frozen=True, slots=True, init=False)
class FusionCandidate:
    rules: tuple[FusionRule, ...]
    evaluation_order: tuple[str, ...]
    recompute_order_by_id: Mapping[str, tuple[str, ...]]
    by_id: Mapping[str, FusionRule]
    producers: ComposedFactProducers
    stability_paths: Mapping[str, StabilityPathSummary]
    formula_plans: Mapping[str, StagedFormulaPlan]
    semantic_fingerprints: Mapping[str, str]
    value_contracts: Mapping[tuple[str, Location], FactValueContract]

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


def _canonical_resolved_formula_plan(plan: ResolvedFormulaPlan) -> str:
    """Include every validator-resolved semantic field, including enrichment."""
    from .registry_definition_fingerprint import _project

    return canonical_json_bytes(_project(plan, set())).decode("utf-8")


def _fusion_semantic_fingerprint(
    rule: FusionRule,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    formula_plan: StagedFormulaPlan | None,
) -> str:
    """Hash resolved execution inputs once, after candidate references validate."""
    inputs = tuple(
        (
            ref.fact_type,
            ref.where.key,
            ref.previous_cycle,
            tuple(sorted(_covered_rooms(ref.where, rooms, zones))),
        )
        for ref in rule.inputs
    )
    strategy = rule.strategy
    if type(strategy) is DirectStrategy:
        strategy_projection: object = ("direct",)
    elif type(strategy) is UnanimityStrategy:
        strategy_projection = ("unanimity", strategy.min_available)
        inputs = tuple(sorted(inputs))
    elif type(strategy) is WeightedQuorumStrategy:
        strategy_projection = (
            "weighted_quorum",
            strategy.threshold,
            strategy.min_available_weight,
            tuple(
                sorted(
                    (ref.fact_type, ref.where.key, ref.previous_cycle, weight)
                    for ref, weight in strategy.weights.items()
                )
            ),
        )
        inputs = tuple(sorted(inputs))
    elif type(strategy) is PrecedenceStrategy:
        strategy_projection = ("precedence",)
    else:
        if formula_plan is None:
            raise ValueError("Formula fingerprint requires its staged binding")
        strategy_projection = (
            "formula",
            formula_plan.formula_id,
            formula_plan.implementation_version,
            formula_plan.configuration_json.decode("utf-8"),
            formula_plan.binding.output_contract,
            tuple(sorted(formula_plan.binding.permitted_previous_positions)),
            formula_plan.binding.destination_rule,
            _canonical_resolved_formula_plan(formula_plan.binding),
        )
    stability = rule.stability
    if type(stability) is Window:
        stability_projection: object = ("symmetric", stability.seconds)
    elif type(stability) is Stability:
        stability_projection = (
            "directional",
            stability.to_true.seconds if stability.to_true is not None else None,
            stability.to_false.seconds if stability.to_false is not None else None,
            stability.unavailable_grace.seconds
            if stability.unavailable_grace is not None
            else None,
        )
    else:
        stability_projection = None
    return sha256(
        canonical_json_bytes(
            (
                rule.fusion_id,
                rule.produces,
                rule.where.key,
                tuple(sorted(_covered_rooms(rule.where, rooms, zones))),
                inputs,
                strategy_projection,
                stability_projection,
            )
        )
    ).hexdigest()


def _validate_strategy(
    rule: FusionRule,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    formula_plan: StagedFormulaPlan | None,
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
    if type(strategy) is FormulaStrategy and formula_plan is None:
        raise ValueError("Formula Fusion requires a registered core formula binding")
    if (
        type(strategy) is FormulaStrategy
        and formula_plan is not None
        and formula_plan.binding.destination_rule == "first_input"
    ):
        if rule.where != rule.inputs[0].where:
            raise ValueError("Formula destination must equal its first input Location")
    elif type(strategy) in (UnanimityStrategy, WeightedQuorumStrategy, FormulaStrategy):
        destination = _covered_rooms(rule.where, rooms, zones)
        for ref in rule.inputs:
            if not _covered_rooms(ref.where, rooms, zones) <= destination:
                raise ValueError("Fusion destination does not cover every input source")


def _own_delay(rule: FusionRule, *, to_true: bool) -> float:
    stability = rule.stability
    if type(stability) is Window:
        return stability.seconds
    if type(stability) is Stability:
        direction = stability.to_true if to_true else stability.to_false
        return direction.seconds if direction is not None else 0.0
    return 0.0


def _summarize_stability_paths(
    order: tuple[str, ...],
    by_id: Mapping[str, FusionRule],
    output_by_key: Mapping[tuple[str, Location], str | None],
) -> Mapping[str, StabilityPathSummary]:
    paths: dict[str, StabilityPathSummary] = {}
    for fusion_id in order:
        rule = by_id[fusion_id]
        directions: list[tuple[Window | None, tuple[str, ...]]] = []
        for to_true in (True, False):
            upstream: list[tuple[float, tuple[str, ...]]] = []
            for ref in rule.inputs:
                if ref.previous_cycle:
                    continue
                producer = output_by_key[(ref.fact_type, ref.where)]
                if producer is None:
                    continue
                summary = paths[producer]
                delay = summary.to_true_delay if to_true else summary.to_false_delay
                path = summary.to_true_path if to_true else summary.to_false_path
                upstream.append((delay.seconds if delay is not None else 0.0, path))
            if not upstream:
                upstream.append((0.0, ()))
            largest = max(delay for delay, _ in upstream)
            parent = min(path for delay, path in upstream if delay == largest)
            total = largest + _own_delay(rule, to_true=to_true)
            if not isfinite(total):
                raise ValueError("Fusion cumulative stability delay is unrepresentable")
            directions.append((Window(total) if total > 0 else None, (*parent, fusion_id)))
        paths[fusion_id] = StabilityPathSummary(
            directions[0][0], directions[0][1], directions[1][0], directions[1][1]
        )
    return MappingProxyType(paths)


def _recompute_orders(
    order: tuple[str, ...], edges: Mapping[str, set[str]]
) -> Mapping[str, tuple[str, ...]]:
    """Freeze each rule's same-cycle downstream closure in topological order."""
    result: dict[str, tuple[str, ...]] = {}
    for root in order:
        affected = {root}
        pending = [root]
        while pending:
            for dependent in edges[pending.pop()]:
                if dependent not in affected:
                    affected.add(dependent)
                    pending.append(dependent)
        result[root] = tuple(fusion_id for fusion_id in order if fusion_id in affected)
    return MappingProxyType(result)


def stage_fusion_candidates(
    rules: tuple[FusionRule, ...],
    *,
    sensors: SensorCandidate,
    rooms: StagedRoomInventory,
    zones: StagedZoneInventory,
    topology: StagedTopology | None = None,
    formulas: CoreFormulaRegistry | None = None,
    person_plan: "PersonProducerPlan | None" = None,
    core_context_claims: tuple[StaticStateClaim, ...] = (),
) -> FusionCandidate:
    """Resolve all rule contracts in one deterministic Fusion DAG order."""
    from .person_producers import PersonProducerPlan

    if type(rules) is not tuple or type(sensors) is not SensorCandidate:
        raise TypeError("Fusion staging requires immutable rules and staged Sensors")
    if person_plan is not None and type(person_plan) is not PersonProducerPlan:
        raise TypeError("Household presence needs a derived Person producer plan")
    if type(core_context_claims) is not tuple:
        raise TypeError("Core context claims need an immutable tuple")
    if person_plan is not None:
        if not all(
            any(sensor is staged for staged in sensors.sensors) for sensor in person_plan.sensors
        ):
            raise ValueError("Person Fusion requires its core Sensors in the same candidate")
        if person_plan.household_rule is not None:
            rules = (*rules, person_plan.household_rule)
    if type(rooms) is not StagedRoomInventory or type(zones) is not StagedZoneInventory:
        raise TypeError("Fusion staging requires staged Rooms and Zones")
    if zones.rooms is not rooms:
        raise ValueError("Fusion spatial candidate does not share Rooms")
    if topology is not None and (
        type(topology) is not StagedTopology or topology.rooms is not rooms
    ):
        raise ValueError("Fusion Topology must share the staged Rooms")
    by_id: dict[str, FusionRule] = {}
    output_by_key: dict[tuple[str, Location], str | None] = {}
    for sensor in sensors.sensors:
        output_by_key[(sensor.fact_type, sensor.where)] = None
    claims: list[StaticStateClaim] = list(sensors.producers.state_claims)
    structured_core_keys: set[tuple[str, Location]] = set()
    for claim in core_context_claims:
        if type(claim) is not StaticStateClaim or (
            claim.fact_type not in ("household.guest_stay", "household.planned_absence")
            or claim.where != Location("casa")
            or claim.owner_id != "layer2.registry"
        ):
            raise ValueError("Fusion core context claim has the wrong identity")
        key = (claim.fact_type, claim.where)
        if key in output_by_key:
            raise ValueError("Duplicate core context state producer")
        output_by_key[key] = None
        structured_core_keys.add(key)
        claims.append(claim)
    if person_plan is not None and person_plan.initial_unavailable_claim is not None:
        # The activation owner emits one unavailable fact for this reserved claim.
        claim = person_plan.initial_unavailable_claim
        empty_presence = (claim.fact_type, claim.where)
        output_by_key[empty_presence] = None
        claims.append(claim)
    for rule in rules:
        if type(rule) is not FusionRule:
            raise TypeError("Fusion staging requires concrete rules")
        rule.__post_init__()
        if rule.produces == "presence.household" and (
            person_plan is None or rule is not person_plan.household_rule
        ):
            raise ValueError("Household presence Fusion is core-derived")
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
    formula_plans: dict[str, StagedFormulaPlan] = {}
    for rule in rules:
        if any((ref.fact_type, ref.where) in structured_core_keys for ref in rule.inputs):
            raise ValueError("Fusion cannot bind a structured input")
        if type(rule.strategy) is FormulaStrategy:
            if type(formulas) is not CoreFormulaRegistry:
                raise ValueError("Formula Fusion requires a registered core formula binding")
            if topology is None:
                raise ValueError("Formula Fusion requires frozen candidate Topology")
        else:
            _validate_strategy(rule, rooms, zones, None)
        for ref in rule.inputs:
            if ref.previous_cycle:
                if type(rule.strategy) is not FormulaStrategy:
                    raise ValueError("Previous-cycle Fusion needs a registered formula self-memory")
                if ref.fact_type != rule.produces or ref.where != rule.where:
                    raise ValueError("Previous-cycle Fusion must be authorized exact self-memory")
                continue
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
    from .declared_context_staging import declared_context_value_contracts
    from .fusion_value_contract import resolve_nonformula_value_contract

    contracts = dict(sensors.value_contracts)
    core_contracts = declared_context_value_contracts()
    for key in structured_core_keys:
        contracts[key] = core_contracts[key]
    if person_plan is not None and person_plan.initial_unavailable_claim is not None:
        contracts[("presence.household", Location("casa"))] = FactValueContract("boolean")
    for fusion_id in order:
        rule = by_id[fusion_id]
        partial: list[FactValueContract | None] = []
        for ref in rule.inputs:
            if ref.previous_cycle:
                partial.append(None)
            else:
                key = (ref.fact_type, ref.where)
                if key not in contracts:
                    raise ValueError("Fusion input value contract is unavailable in DAG order")
                partial.append(contracts[key])
        strategy = rule.strategy
        if type(strategy) is FormulaStrategy:
            assert formulas is not None
            registered: RegisteredFormula = formulas.resolve(strategy.formula_id)
            if registered.min_inputs > len(rule.inputs):
                raise ValueError("Formula available-input floor exceeds configured inputs")
            configuration = freeze_formula_configuration(strategy.configuration)
            compiled = registered.compile_configuration(configuration)
            declared = registered.declare_output_contract(compiled, tuple(partial))
            if type(declared) is not FactValueContract:
                raise TypeError("Formula declarer must return a value contract")
            declared.__post_init__()
            if declared.kind == "structured":
                raise ValueError("Formula cannot declare a structured output")
            input_contracts = tuple(declared if item is None else item for item in partial)
            if any(item.kind == "structured" for item in input_contracts):
                raise ValueError("Formula cannot bind a structured input")
            assert topology is not None
            sensor_by_key = {(sensor.fact_type, sensor.where): sensor for sensor in sensors.sensors}
            staged_inputs: list[StagedFormulaInput] = []
            for ref, contract in zip(rule.inputs, input_contracts, strict=True):
                key = (ref.fact_type, ref.where)
                source_sensor = sensor_by_key.get(key)
                if ref.previous_cycle:
                    staged_inputs.append(StagedFormulaInput(contract, "fusion", rule.fusion_id))
                elif source_sensor is not None:
                    staged_inputs.append(
                        StagedFormulaInput(
                            contract,
                            "sensor",
                            source_sensor.sensor_id,
                            source_sensor.physical_evidence_admission,
                            source_sensor.correlation_group,
                        )
                    )
                elif (producer_id := output_by_key[key]) is not None:
                    staged_inputs.append(StagedFormulaInput(contract, "fusion", producer_id))
                else:
                    staged_inputs.append(StagedFormulaInput(contract, "core", ref.fact_type))
            binding = registered.validate_binding(
                rule, strategy, compiled, tuple(staged_inputs), freeze_formula_topology(topology)
            )
            if type(binding) is not ResolvedFormulaPlan:
                raise TypeError("Core Formula validator must return a resolved plan")
            binding.__post_init__()
            if binding.output_contract != declared:
                raise ValueError("Formula validator changed its declared output contract")
            actual_previous = frozenset(
                index for index, ref in enumerate(rule.inputs) if ref.previous_cycle
            )
            if binding.permitted_previous_positions != actual_previous:
                raise ValueError("Core formula did not authorize exact previous-cycle positions")
            plan = StagedFormulaPlan(
                registered.formula_id,
                registered.implementation_version,
                canonical_json_bytes(configuration),
                binding,
            )
            _validate_strategy(rule, rooms, zones, plan)
            formula_plans[fusion_id] = plan
            output_contract = declared
        else:
            output_contract = resolve_nonformula_value_contract(
                strategy, tuple(item for item in partial if item is not None)
            )
        if type(rule.stability) is Stability and output_contract.kind != "boolean":
            raise ValueError("Directional Stability requires a boolean output contract")
        validate_cooking_heat_source_contract(
            rule.produces, rule.fusion_id, rule.where, output_contract
        )
        contracts[(rule.produces, rule.where)] = output_contract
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
    object.__setattr__(result, "recompute_order_by_id", _recompute_orders(tuple(order), edges))
    object.__setattr__(result, "by_id", MappingProxyType(by_id))
    object.__setattr__(result, "producers", producers)
    object.__setattr__(
        result,
        "stability_paths",
        _summarize_stability_paths(tuple(order), by_id, output_by_key),
    )
    object.__setattr__(result, "formula_plans", MappingProxyType(formula_plans))
    object.__setattr__(result, "value_contracts", MappingProxyType(contracts))
    object.__setattr__(
        result,
        "semantic_fingerprints",
        MappingProxyType(
            {
                fusion_id: _fusion_semantic_fingerprint(
                    rule, rooms, zones, formula_plans.get(fusion_id)
                )
                for fusion_id, rule in by_id.items()
            }
        ),
    )
    return result
