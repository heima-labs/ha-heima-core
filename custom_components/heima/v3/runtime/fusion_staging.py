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
from .quiet_hours_contract import (
    FIXED_CASA_BOOLEAN_FACT_TYPES,
    validate_fixed_casa_boolean_claim_contract,
)
from .room_staging import StagedRoomInventory
from .sensor_staging import SensorCandidate, qualifying_weather_sensor
from .staging_error import StagingErrorCode, StagingFailure
from .topology_staging import StagedTopology
from .zone_staging import StagedZoneInventory

if TYPE_CHECKING:
    from .person_producers import PersonProducerPlan


def _identifier(value: object, label: str, path: str) -> None:
    if type(value) is not str:
        raise StagingFailure("invalid_type", path, f"{label} needs a string")
    if not value:
        raise StagingFailure("required", path, f"{label} must be nonempty")
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, f"{label} is invalid") from error


def _location(value: object, path: str, message: str) -> None:
    if type(value) is not Location:
        raise StagingFailure("invalid_type", path, message)
    try:
        Location.__post_init__(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, message) from error


def _window(value: Window, path: str) -> None:
    try:
        Window.__post_init__(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("out_of_range", path, "Fusion stability Window is invalid") from error


def _rule_failure(
    rule: "FusionRule",
    code: StagingErrorCode,
    path: str | None,
    message: str,
    params: dict[str, str | int | float | bool] | None = None,
) -> StagingFailure:
    return StagingFailure(code, path, message, params).bind("layer2", "fusion_rule", rule.fusion_id)


@dataclass(frozen=True, slots=True)
class FactRef:
    fact_type: str
    where: Location
    previous_cycle: bool = False

    def __post_init__(self) -> None:
        try:
            validate_fact_type(self.fact_type)
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/fact_type", "Fusion input fact type is invalid"
            ) from error
        _location(self.where, "/where", "Fusion input Location is invalid")


def fact_ref_key_bytes(ref: FactRef) -> bytes:
    """Canonical Layer-2 definition bytes used to order FactRef mapping rows."""
    where = ref.where
    return canonical_json_bytes(
        {
            "fact_type": ref.fact_type,
            "where": {
                "scope": where.scope,
                "room_id": where.room_id,
                "zone_id": where.zone_id,
                "room_ids": None if where.room_ids is None else sorted(where.room_ids),
            },
            "previous_cycle": ref.previous_cycle,
        }
    )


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
            raise StagingFailure("invalid_type", "/weights", "Quorum weights require a mapping")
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
        _identifier(self.formula_id, "Formula core id", "/formula_id")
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
        for name, value in (
            ("to_true", self.to_true),
            ("to_false", self.to_false),
            ("unavailable_grace", self.unavailable_grace),
        ):
            if value is not None:
                if type(value) is not Window:
                    raise StagingFailure(
                        "invalid_type",
                        f"/{name}",
                        "Fusion stability needs positive Windows",
                    )
                _window(value, f"/{name}")


@dataclass(frozen=True, slots=True)
class FusionRule:
    fusion_id: str
    inputs: tuple[FactRef, ...]
    strategy: FusionStrategy
    produces: str
    where: Location
    stability: Window | Stability | None = None

    def __post_init__(self) -> None:
        _identifier(self.fusion_id, "Fusion id", "/fusion_id")
        if not self.inputs:
            raise StagingFailure("required", "/inputs", "Fusion needs nonempty immutable inputs")
        seen: set[FactRef] = set()
        for index, ref in enumerate(self.inputs):
            if type(ref) is not FactRef:
                raise StagingFailure(
                    "invalid_type", f"/inputs/{index}", "Fusion input is no FactRef"
                )
            try:
                ref.__post_init__()
            except StagingFailure as failure:
                raise failure.prefix(f"/inputs/{index}") from failure
            if ref in seen:
                raise StagingFailure(
                    "duplicate",
                    f"/inputs/{index}",
                    "Fusion has a repeated logical FactRef",
                )
            seen.add(ref)
        if type(self.strategy) not in (
            DirectStrategy,
            UnanimityStrategy,
            WeightedQuorumStrategy,
            PrecedenceStrategy,
            FormulaStrategy,
        ):
            raise StagingFailure(
                "invalid_type", "/strategy", "Fusion needs one closed core strategy"
            )
        try:
            validate_fact_type(self.produces)
        except (TypeError, ValueError) as error:
            raise StagingFailure(
                "invalid_value", "/produces", "Fusion output fact type is invalid"
            ) from error
        _location(self.where, "/where", "Fusion Location is invalid")
        if self.stability is not None:
            if type(self.stability) is Window:
                _window(self.stability, "/stability")
            elif type(self.stability) is Stability:
                try:
                    Stability.__post_init__(self.stability)
                except StagingFailure as failure:
                    raise failure.prefix("/stability") from failure
                if type(self.strategy) not in (
                    UnanimityStrategy,
                    WeightedQuorumStrategy,
                    FormulaStrategy,
                ):
                    raise StagingFailure(
                        "invalid_value",
                        "/stability",
                        "Directional Stability requires a boolean strategy",
                    )
            else:
                raise StagingFailure(
                    "invalid_type",
                    "/stability",
                    "Fusion stability requires a Window or Stability",
                )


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
    generated_ids: frozenset[str]
    evaluation_order: tuple[str, ...]
    recompute_order_by_id: Mapping[str, tuple[str, ...]]
    by_id: Mapping[str, FusionRule]
    producers: ComposedFactProducers
    stability_paths: Mapping[str, StabilityPathSummary]
    formula_plans: Mapping[str, StagedFormulaPlan]
    semantic_fingerprints: Mapping[str, str]
    value_contracts: Mapping[tuple[str, Location], FactValueContract]
    initial_casa_unavailable_claim: StaticStateClaim | None
    casa_diagnostics: tuple[str, ...]
    room_occupancy_diagnostics: tuple[str, ...]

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
            raise _rule_failure(
                rule,
                "unknown_reference",
                None,
                "Formula fingerprint requires its staged binding",
            )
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
            raise _rule_failure(
                rule,
                "invalid_value",
                None,
                "Direct Fusion requires one same-location input",
            )
    elif type(strategy) is UnanimityStrategy:
        if type(strategy.min_available) is not int or not 1 <= strategy.min_available <= len(
            rule.inputs
        ):
            raise _rule_failure(
                rule,
                "out_of_range",
                "/min_available",
                "Unanimity min_available is outside input count",
                {"min": 1, "max": len(rule.inputs)},
            )
    elif type(strategy) is WeightedQuorumStrategy:
        try:
            WeightedQuorumStrategy.__post_init__(strategy)
        except StagingFailure as failure:
            raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure

        for index, (ref, weight) in enumerate(
            sorted(strategy.weights.items(), key=lambda item: fact_ref_key_bytes(item[0]))
        ):
            if ref not in rule.inputs:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    f"/strategy/weights/{index}/key",
                    "Quorum has an unknown input or invalid weight",
                )
            if not _positive_number(weight):
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    f"/strategy/weights/{index}/value",
                    "Quorum has an unknown input or invalid weight",
                )
        total = sum(strategy.weights.get(ref, 1.0) for ref in rule.inputs)
        if not isfinite(total):
            raise _rule_failure(
                rule,
                "invalid_value",
                "/weights",
                "Quorum total configured weight must be finite",
            )
        if not _positive_number(strategy.threshold) or strategy.threshold > total:
            raise _rule_failure(
                rule,
                "out_of_range",
                "/threshold",
                "Quorum threshold is outside configured weight",
                {"max": total},
            )
        if (
            not _nonnegative_number(strategy.min_available_weight)
            or strategy.min_available_weight > total
        ):
            raise _rule_failure(
                rule,
                "out_of_range",
                "/min_available_weight",
                "Quorum available-weight floor is outside configured weight",
                {"min": 0, "max": total},
            )
    if type(strategy) is FormulaStrategy and formula_plan is None:
        raise _rule_failure(
            rule,
            "unknown_reference",
            None,
            "Formula Fusion requires a registered core formula binding",
        )
    if (
        type(strategy) is FormulaStrategy
        and formula_plan is not None
        and formula_plan.binding.destination_rule == "first_input"
    ):
        if rule.where != rule.inputs[0].where:
            raise _rule_failure(
                rule,
                "invalid_value",
                "/where",
                "Formula destination must equal its first input Location",
            )
    elif type(strategy) in (UnanimityStrategy, WeightedQuorumStrategy, FormulaStrategy):
        destination = _covered_rooms(rule.where, rooms, zones)
        for index, ref in enumerate(rule.inputs):
            if not _covered_rooms(ref.where, rooms, zones) <= destination:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    f"/inputs/{index}/where",
                    "Fusion destination does not cover every input source",
                )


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
                raise _rule_failure(
                    rule,
                    "out_of_range",
                    "/stability",
                    "Fusion cumulative stability delay is unrepresentable",
                )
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


def _derive_room_occupancy(
    sensors: SensorCandidate,
    rooms: StagedRoomInventory,
    generated_stability: Mapping[str, Stability] | None = None,
) -> tuple[tuple[FusionRule, ...], tuple[str, ...]]:
    """Derive each Room producer from its registered evidence Sensors."""
    generated: list[FusionRule] = []
    diagnostics: list[str] = []
    for room in sorted(rooms.rooms, key=lambda item: item.room_id):
        where = Location("room", room_id=room.room_id)
        evidence = sorted(
            (
                sensor
                for sensor in sensors.sensors
                if sensor.where == where and sensor.fact_type.startswith("occupancy.evidence.")
            ),
            key=lambda sensor: sensor.sensor_id,
        )
        if not evidence:
            continue
        weights: dict[str, float] = {}
        reliability_by_group: dict[str, float] = {}
        bindings: list[dict[str, object]] = []
        for index, sensor in enumerate(evidence):
            admission = cast(str, sensor.physical_evidence_admission)
            group = cast(str, sensor.correlation_group)
            weight = 1.0 if admission == "immediate" else 0.5
            weights.setdefault(group, weight)
            reliability_by_group[group] = min(
                reliability_by_group.get(group, sensor.reliability), sensor.reliability
            )
            bindings.append(
                {
                    "input_index": index,
                    "role": "primary" if admission == "immediate" else "supporting",
                    "true_weight": weight,
                    "false_weight": 1.0,
                    "required_for_false": True,
                }
            )
        false_threshold = min(1.0, sum(reliability_by_group.values()))
        if sum(weights.values()) < 1.0 or false_threshold <= 0:
            diagnostics.append(
                f"insufficient_inputs:{room.room_id}:"
                + ",".join(sensor.sensor_id for sensor in evidence)
            )
            continue
        generated.append(
            FusionRule(
                f"room_occupancy.{room.room_id}",
                (
                    *(FactRef(sensor.fact_type, where) for sensor in evidence),
                    FactRef("occupancy.physical", where, previous_cycle=True),
                ),
                FormulaStrategy(
                    "physical_evidence.weighted_evidence",
                    {
                        "bindings": bindings,
                        "true_threshold": 1.0,
                        "false_threshold": false_threshold,
                    },
                ),
                "occupancy.physical",
                where,
                (generated_stability or {}).get(
                    f"room_occupancy.{room.room_id}",
                    generated_stability_default(f"room_occupancy.{room.room_id}"),
                ),
            )
        )
    return tuple(generated), tuple(diagnostics)


def generated_stability_default(fusion_id: str) -> Stability:
    """Return the derivation-owned default for an existing generated rule."""
    if fusion_id.startswith("room_occupancy."):
        return Stability(to_false=Window(120))
    if fusion_id == "casa_occupancy":
        return Stability(unavailable_grace=Window(300))
    if fusion_id == "presence.household":
        return Stability(Window(120), Window(600), Window(300))
    raise ValueError("Rule is not core-generated")


def is_core_generated_fusion_id(fusion_id: str) -> bool:
    """Reserve core derivation names even before their rules are staged."""
    return fusion_id.startswith("room_occupancy.") or fusion_id in (
        "casa_occupancy",
        "presence.household",
    )


def _derive_casa_occupancy(
    rules: tuple[FusionRule, ...],
    sensors: SensorCandidate,
    rooms: StagedRoomInventory,
    person_plan: "PersonProducerPlan | None",
    generated_stability: Mapping[str, Stability] | None = None,
) -> tuple[FusionRule | None, tuple[str, ...]]:
    """Derive the canonical casa inputs from the complete staged producer inventory."""
    casa = Location("casa")
    produced = {(sensor.fact_type, sensor.where) for sensor in sensors.sensors}
    produced.update((rule.produces, rule.where) for rule in rules)
    missing_rooms: list[str] = []
    selected: list[tuple[FactRef, str, float, str, str]] = []
    for room in sorted(rooms.rooms, key=lambda item: item.room_id):
        where = Location("room", room_id=room.room_id)
        if ("occupancy.physical", where) not in produced:
            missing_rooms.append(room.room_id)
            continue
        selected.append(
            (
                FactRef("occupancy.physical", where),
                "primary",
                1.0,
                "immediate",
                f"room:{room.room_id}",
            )
        )
    people = sorted(
        (() if person_plan is None else person_plan.sensors),
        key=lambda sensor: sensor.sensor_id,
    )
    person_count = len(people)
    person_weight = 1 / (2 * person_count + 1) if people else 0.0
    core_profiles = {
        group: (role, weight, admission) for _, role, weight, admission, group in selected
    }
    core_profiles.update(
        (f"person.{person.sensor_id}", ("supporting", person_weight, "corroborating"))
        for person in people
    )
    person_ids = {person.sensor_id for person in people}
    casa_sensors = sorted(
        (
            sensor
            for sensor in sensors.sensors
            if sensor.where == casa
            and sensor.fact_type.startswith("occupancy.evidence.")
            and sensor.sensor_id not in person_ids
        ),
        key=lambda sensor: sensor.sensor_id,
    )
    for sensor in casa_sensors:
        admission = sensor.physical_evidence_admission
        group = sensor.correlation_group
        assert admission is not None and group is not None
        role = "primary" if admission == "immediate" else "supporting"
        weight = 1.0 if admission == "immediate" else 0.5
        if group in core_profiles and core_profiles[group] != (role, weight, admission):
            raise StagingFailure(
                "conflict",
                "/correlation_group",
                "Casa Sensor conflicts with a core evidence group",
            ).bind("layer2", "sensor", sensor.sensor_id)
        selected.append((FactRef(sensor.fact_type, casa), role, weight, admission, group))
    for person in people:
        selected.append(
            (
                FactRef(person.fact_type, casa),
                "supporting",
                person_weight,
                "corroborating",
                f"person.{person.sensor_id}",
            )
        )
    diagnostics = tuple(f"room_without_occupancy_producer:{room_id}" for room_id in missing_rooms)
    true_weight_by_group: dict[str, float] = {}
    for _, _, weight, _, group in selected:
        true_weight_by_group.setdefault(group, weight)
    if sum(true_weight_by_group.values()) < 1.0:
        detail = (
            "insufficient_inputs:"
            + ",".join(ref.fact_type + "@" + str(ref.where.key) for ref, *_ in selected)
            if selected
            else "no_input"
        )
        return None, (*diagnostics, detail)
    bindings = [
        {
            "input_index": index,
            "role": role,
            "true_weight": weight,
            "false_weight": 1.0,
            "required_for_false": True,
        }
        for index, (_, role, weight, _, _) in enumerate(selected)
    ]
    return FusionRule(
        "casa_occupancy",
        tuple(ref for ref, *_ in selected),
        FormulaStrategy(
            "physical_evidence.weighted_evidence",
            {
                "bindings": bindings,
                "true_threshold": 1.0,
                "false_threshold": 1.0,
            },
        ),
        "occupancy.physical",
        casa,
        (generated_stability or {}).get(
            "casa_occupancy", generated_stability_default("casa_occupancy")
        ),
    ), diagnostics


def qualifying_hazard_fusion(rule: FusionRule, sensors: SensorCandidate) -> bool:
    """Admit only above hysteresis over the matching casa measurement Sensor."""
    strategy = rule.strategy
    if not isinstance(strategy, FormulaStrategy):
        return False
    if strategy.formula_id != "numeric.hysteresis_condition.v1":
        return False
    if cast(Mapping[str, object], strategy.configuration).get("direction") != "above":
        return False
    source = rule.inputs[0]
    sensor = next(
        (
            item
            for item in sensors.sensors
            if (item.fact_type, item.where) == (source.fact_type, source.where)
        ),
        None,
    )
    if sensor is None:
        return False
    return qualifying_weather_sensor(sensor, FIXED_CASA_BOOLEAN_FACT_TYPES[rule.produces])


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
    generated_stability: Mapping[str, Stability] | None = None,
) -> FusionCandidate:
    """Resolve all rule contracts in one deterministic Fusion DAG order."""
    from .person_producers import PersonProducerPlan

    if person_plan is not None and type(person_plan) is not PersonProducerPlan:
        raise StagingFailure(
            "invalid_type",
            None,
            "Household presence needs a derived Person producer plan",
        )
    if person_plan is not None and not all(
        any(sensor is staged for staged in sensors.sensors) for sensor in person_plan.sensors
    ):
        raise StagingFailure(
            "conflict",
            None,
            "Person Fusion requires its core Sensors in the same candidate",
        )
    for rule in rules:
        if rule.fusion_id.startswith("room_occupancy."):
            raise _rule_failure(
                rule, "conflict", "/fusion_id", "Room occupancy Fusion id is reserved"
            )
        if rule.produces == "occupancy.physical" and rule.where.scope == "room":
            raise _rule_failure(rule, "conflict", "/where", "Room occupancy Fusion is core-derived")
        if rule.fusion_id == "casa_occupancy":
            raise _rule_failure(
                rule, "conflict", "/fusion_id", "Casa occupancy Fusion id is reserved"
            )
        if rule.produces == "occupancy.physical" and rule.where == Location("casa"):
            raise _rule_failure(rule, "conflict", "/where", "Casa occupancy Fusion is core-derived")
    room_rules, room_occupancy_diagnostics = _derive_room_occupancy(
        sensors, rooms, generated_stability
    )
    rules = (*rules, *room_rules)
    casa_rule, casa_diagnostics = _derive_casa_occupancy(
        rules, sensors, rooms, person_plan, generated_stability
    )
    initial_casa_claim = (
        StaticStateClaim("occupancy.physical", Location("casa"), "layer2.registry")
        if casa_rule is None
        else None
    )
    rules = (*rules, *((casa_rule,) if casa_rule is not None else ()))
    if person_plan is not None and person_plan.household_rule is not None:
        rules = (*rules, person_plan.household_rule)
    if zones.rooms is not rooms:
        raise StagingFailure("conflict", None, "Fusion spatial candidate does not share Rooms")
    if topology is not None and (
        type(topology) is not StagedTopology or topology.rooms is not rooms
    ):
        raise StagingFailure("conflict", None, "Fusion Topology must share the staged Rooms")
    by_id: dict[str, FusionRule] = {}
    output_by_key: dict[tuple[str, Location], str | None] = {}
    for sensor in sensors.sensors:
        output_by_key[(sensor.fact_type, sensor.where)] = None
    claims: list[StaticStateClaim] = list(sensors.producers.state_claims)
    structured_core_keys: set[tuple[str, Location]] = set()
    for claim in core_context_claims:
        if (
            claim.fact_type not in ("household.guest_stay", "household.planned_absence")
            or claim.where != Location("casa")
            or claim.owner_id != "layer2.registry"
        ):
            raise StagingFailure(
                "invalid_value",
                None,
                "Fusion core context claim has the wrong identity",
            )
        key = (claim.fact_type, claim.where)
        if key in output_by_key:
            raise StagingFailure("duplicate", None, "Duplicate core context state producer")
        output_by_key[key] = None
        structured_core_keys.add(key)
        claims.append(claim)
    if person_plan is not None and person_plan.initial_unavailable_claim is not None:
        # The activation owner emits one unavailable fact for this reserved claim.
        claim = person_plan.initial_unavailable_claim
        empty_presence = (claim.fact_type, claim.where)
        output_by_key[empty_presence] = None
        claims.append(claim)
    if initial_casa_claim is not None:
        output_by_key[(initial_casa_claim.fact_type, initial_casa_claim.where)] = None
        claims.append(initial_casa_claim)
    for rule in rules:
        try:
            rule.__post_init__()
        except StagingFailure as failure:
            raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
        if rule.produces == "presence.household" and (
            person_plan is None or rule is not person_plan.household_rule
        ):
            raise _rule_failure(
                rule,
                "unsupported",
                "/produces",
                "Household presence Fusion is core-derived",
            )
        if rule.fusion_id in by_id:
            raise _rule_failure(rule, "duplicate", "/fusion_id", "Duplicate Fusion id")
        output = (rule.produces, rule.where)
        if output in output_by_key:
            raise _rule_failure(
                rule, "duplicate", "/where", "Duplicate Sensor/Fusion state producer"
            )
        by_id[rule.fusion_id] = rule
        output_by_key[output] = rule.fusion_id
        claims.append(StaticStateClaim(rule.produces, rule.where, "layer2.registry"))
    edges: dict[str, set[str]] = {fusion_id: set() for fusion_id in by_id}
    indegree = {fusion_id: 0 for fusion_id in by_id}
    formula_plans: dict[str, StagedFormulaPlan] = {}
    for rule in rules:
        for index, ref in enumerate(rule.inputs):
            if (ref.fact_type, ref.where) in structured_core_keys:
                raise _rule_failure(
                    rule,
                    "unsupported",
                    f"/inputs/{index}/fact_type",
                    "Fusion cannot bind a structured input",
                )
        if type(rule.strategy) is FormulaStrategy:
            if type(formulas) is not CoreFormulaRegistry:
                raise _rule_failure(
                    rule,
                    "unknown_reference",
                    None,
                    "Formula Fusion requires a registered core formula binding",
                )
            if topology is None:
                raise _rule_failure(
                    rule,
                    "unknown_reference",
                    None,
                    "Formula Fusion requires frozen candidate Topology",
                )
        else:
            _validate_strategy(rule, rooms, zones, None)
        for index, ref in enumerate(rule.inputs):
            if ref.previous_cycle:
                if type(rule.strategy) is not FormulaStrategy:
                    raise _rule_failure(
                        rule,
                        "unsupported",
                        f"/inputs/{index}",
                        "Previous-cycle Fusion needs a registered formula self-memory",
                    )
                if ref.fact_type != rule.produces or ref.where != rule.where:
                    raise _rule_failure(
                        rule,
                        "invalid_value",
                        f"/inputs/{index}",
                        "Previous-cycle Fusion must be authorized exact self-memory",
                    )
                continue
            key = (ref.fact_type, ref.where)
            if key not in output_by_key:
                raise _rule_failure(
                    rule,
                    "unknown_reference",
                    f"/inputs/{index}/fact_type",
                    "Fusion input has no staged state producer",
                    {"reference_kind": "state_producer"},
                )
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
        raise _rule_failure(
            by_id[min(set(by_id) - set(order))],
            "conflict",
            "/inputs",
            "Fusion current-cycle dependency graph has a cycle",
        )
    from .declared_context_staging import declared_context_value_contracts
    from .fusion_value_contract import resolve_nonformula_value_contract

    contracts = dict(sensors.value_contracts)
    core_contracts = declared_context_value_contracts()
    for key in structured_core_keys:
        contracts[key] = core_contracts[key]
    if person_plan is not None and person_plan.initial_unavailable_claim is not None:
        contracts[("presence.household", Location("casa"))] = FactValueContract("boolean")
    if initial_casa_claim is not None:
        contracts[("occupancy.physical", Location("casa"))] = FactValueContract("boolean")
    for fusion_id in order:
        rule = by_id[fusion_id]
        partial: list[FactValueContract | None] = []
        for index, ref in enumerate(rule.inputs):
            if ref.previous_cycle:
                partial.append(None)
            else:
                key = (ref.fact_type, ref.where)
                if key not in contracts:
                    raise _rule_failure(
                        rule,
                        "unknown_reference",
                        f"/inputs/{index}/fact_type",
                        "Fusion input value contract is unavailable in DAG order",
                        {"reference_kind": "value_contract"},
                    )
                partial.append(contracts[key])
        strategy = rule.strategy
        if type(strategy) is FormulaStrategy:
            assert formulas is not None
            try:
                registered: RegisteredFormula = formulas.resolve(strategy.formula_id)
            except ValueError as error:
                raise _rule_failure(
                    rule,
                    "unknown_reference",
                    "/formula_id",
                    "Formula id is not registered by core",
                    {"reference_kind": "formula"},
                ) from error
            if registered.min_inputs > len(rule.inputs):
                raise _rule_failure(
                    rule,
                    "out_of_range",
                    "/inputs",
                    "Formula available-input floor exceeds configured inputs",
                    {"min": registered.min_inputs},
                )
            try:
                configuration = freeze_formula_configuration(strategy.configuration)
            except StagingFailure as failure:
                raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
            try:
                compiled = registered.compile_configuration(configuration)
            except StagingFailure as failure:
                raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
            except (ValueError, TypeError) as error:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    "/strategy/configuration",
                    "Formula configuration rejected by its compiler",
                ) from error
            try:
                declared = registered.declare_output_contract(compiled, tuple(partial))
            except StagingFailure as failure:
                raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
            if type(declared) is not FactValueContract:
                raise _rule_failure(
                    rule,
                    "invalid_type",
                    None,
                    "Formula declarer must return a value contract",
                )
            try:
                declared.__post_init__()
            except (TypeError, ValueError) as error:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    None,
                    "Formula declared an invalid value contract",
                ) from error
            if declared.kind == "structured":
                raise _rule_failure(
                    rule,
                    "unsupported",
                    None,
                    "Formula cannot declare a structured output",
                )
            input_contracts = tuple(declared if item is None else item for item in partial)
            for index, item in enumerate(input_contracts):
                if item.kind == "structured":
                    raise _rule_failure(
                        rule,
                        "unsupported",
                        f"/inputs/{index}/fact_type",
                        "Formula cannot bind a structured input",
                    )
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
                            source_sensor.physical_evidence_vacancy,
                        )
                    )
                elif (producer_id := output_by_key[key]) is not None:
                    staged_inputs.append(StagedFormulaInput(contract, "fusion", producer_id))
                else:
                    staged_inputs.append(StagedFormulaInput(contract, "core", ref.fact_type))
            try:
                binding = registered.validate_binding(
                    rule,
                    strategy,
                    compiled,
                    tuple(staged_inputs),
                    freeze_formula_topology(topology),
                )
            except StagingFailure as failure:
                raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
            if type(binding) is not ResolvedFormulaPlan:
                raise _rule_failure(
                    rule,
                    "invalid_type",
                    None,
                    "Core Formula validator must return a resolved plan",
                )
            try:
                binding.__post_init__()
            except (TypeError, ValueError) as error:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    None,
                    "Core Formula validator returned an invalid plan",
                ) from error
            if binding.output_contract != declared:
                raise _rule_failure(
                    rule,
                    "conflict",
                    None,
                    "Formula validator changed its declared output contract",
                )
            actual_previous = frozenset(
                index for index, ref in enumerate(rule.inputs) if ref.previous_cycle
            )
            if binding.permitted_previous_positions != actual_previous:
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    "/inputs",
                    "Core formula did not authorize exact previous-cycle positions",
                )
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
            raise _rule_failure(
                rule,
                "invalid_value",
                "/stability",
                "Directional Stability requires a boolean output contract",
            )
        try:
            validate_fixed_casa_boolean_claim_contract(
                rule.produces, output_contract, "/configuration", where=rule.where
            )
        except StagingFailure as failure:
            raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
        if rule.produces == "security.alarm_mode":
            raise _rule_failure(rule, "invalid_value", "/produces", "Alarm mode needs a Sensor")
        if rule.produces == "privacy.active":
            raise _rule_failure(rule, "invalid_value", "/produces", "Privacy needs a Sensor")
        if rule.produces in (
            "environment.wind_hazard",
            "environment.precipitation_hazard",
        ):
            if not qualifying_hazard_fusion(rule, sensors):
                raise _rule_failure(
                    rule,
                    "invalid_value",
                    "/strategy",
                    "Hazard needs above hysteresis over a matching casa measurement Sensor",
                )
        try:
            validate_cooking_heat_source_contract(
                rule.produces,
                rule.fusion_id,
                rule.where,
                output_contract,
                paths=("/fusion_id", "/where", "/configuration"),
            )
        except StagingFailure as failure:
            raise failure.bind("layer2", "fusion_rule", rule.fusion_id) from failure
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
    object.__setattr__(
        result,
        "generated_ids",
        frozenset(
            rule.fusion_id
            for rule in (
                *room_rules,
                *((casa_rule,) if casa_rule is not None else ()),
                *(
                    (person_plan.household_rule,)
                    if person_plan is not None and person_plan.household_rule is not None
                    else ()
                ),
            )
        ),
    )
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
    object.__setattr__(result, "initial_casa_unavailable_claim", initial_casa_claim)
    object.__setattr__(result, "casa_diagnostics", casa_diagnostics)
    object.__setattr__(result, "room_occupancy_diagnostics", room_occupancy_diagnostics)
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
