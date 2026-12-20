"""Closed Initial-V3 Reaction guard capabilities used by routine bundles (Layer 5 §3.2)."""

from collections.abc import Iterable, Mapping
from math import isfinite
from typing import cast

from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.fact_value_contract import FactValueContract
from ..contracts.house_facts import HouseFact
from ..contracts.location import Location
from .fusion_staging import FormulaStrategy, FusionRule
from .registry_candidate import RegistryCandidate
from .sensor_staging import SensorDefinition, qualifying_weather_sensor
from .staging_error import StagingFailure

OCCUPANCY_BINDING: dict[str, object] = {
    "capability_id": "occupancy",
    "version": "1",
    "fact_type": "occupancy",
    "where": {"scope": "casa", "room_id": None},
}
DEFAULT_GUARD_BINDINGS: dict[str, dict[str, object]] = {
    "occupancy": OCCUPANCY_BINDING,
}


def public_default_guard_binding(capability_id: str) -> dict[str, object] | None:
    """Project a capability default into the Layer-8 guard profile format."""
    binding = DEFAULT_GUARD_BINDINGS.get(capability_id)
    if binding is None:
        return None
    where = cast(dict[str, object], binding["where"])
    return {
        "capability": {
            "capability_id": binding["capability_id"],
            "version": binding["version"],
        },
        "canonical_binding": {
            "fact_type": binding["fact_type"],
            "where": {
                "scope": where["scope"],
                "room_id": where.get("room_id"),
                "zone_id": where.get("zone_id"),
                "room_ids": None,
            },
        },
    }


# The routine guard contract owns the passing value (L5 §3.2); bindings carry only the FactRef.
OCCUPANCY_PASS_VALUE = "present"
_AMBIENT_DARK_FIELDS = frozenset({"capability_id", "version", "fact_type", "where"})
_HYSTERESIS = "numeric.hysteresis_condition.v1"
AMBIENT_DARK_STRATEGY_ID = _HYSTERESIS
AMBIENT_DARK_BINDING_VERSION = "1"
AMBIENT_DARK_PARAMETERS = {"direction": "below"}
AMBIENT_DARK_INPUT_SLOTS = ("illuminance",)
AMBIENT_DARK_LOCATION_KINDS = frozenset({"room", "zone", "casa"})
_SOLAR_ELEVATION = ("external.solar_elevation", Location("casa"))

# routine.actuation_bundle.guards.v1: permitted capabilities in canonical order.
ROUTINE_PERMITTED_CAPABILITIES = (
    "ambient_dark",
    "occupancy",
    "opening_security",
    "precipitation",
    "quiet_hours.v1",
    "wind",
)
WEATHER_HAZARD_FACT_TYPES = {
    "wind": "environment.wind_hazard",
    "precipitation": "environment.precipitation_hazard",
}
QUIET_HOURS_FACT_TYPE = "quiet_hours.active"
QUIET_HOURS_WHERE = Location("casa")
QUIET_HOURS_CONTRACT = FactValueContract("boolean")


def routine_required_capabilities(member_variants: tuple[str, ...]) -> tuple[str, ...]:
    """Union the required guard capabilities of the compiled bundle members."""
    return ("occupancy",) if any(variant != "safe_direction" for variant in member_variants) else ()


def binding_location(value: object, path: str) -> Location:
    """Decode one archived binding Location: casa, one Room or one Zone."""
    if type(value) is not dict or value.keys() not in (
        {"scope", "room_id"},
        {"scope", "zone_id"},
    ):
        raise StagingFailure("invalid_value", path, "Guard Location needs casa, a Room or a Zone")
    row = cast(dict[str, object], value)
    try:
        if row == {"scope": "casa", "room_id": None}:
            return Location("casa")
        if row["scope"] == "room" and "room_id" in row:
            return Location("room", room_id=cast(str, row["room_id"]))
        if row["scope"] == "zone" and "zone_id" in row:
            return Location("zone", zone_id=cast(str, row["zone_id"]))
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, "Guard Location is invalid") from error
    raise StagingFailure("invalid_value", path, "Guard Location needs casa, a Room or a Zone")


def fixed_opening_security_binding(registry: RegistryCandidate) -> dict[str, object]:
    """Freeze the casa occupancy and optional alarm Sensor refs for this generation."""
    alarm = next(
        (
            sensor
            for sensor in registry.sensors.sensors
            if sensor.fact_type == "security.alarm_mode"
        ),
        None,
    )
    return {
        "occupancy": {"fact_type": "occupancy", "where": {"scope": "casa", "room_id": None}},
        "alarm_mode": (
            {"fact_type": "security.alarm_mode", "where": {"scope": "casa", "room_id": None}}
            if alarm is not None
            else None
        ),
    }


def validate_opening_security_binding(
    binding: Mapping[str, object], path: str, registry: RegistryCandidate
) -> None:
    if binding != {
        "capability_id": "opening_security",
        "version": "1",
        **fixed_opening_security_binding(registry),
    }:
        raise StagingFailure(
            "invalid_value", path, "Opening security needs the fixed composed binding"
        )


def opening_security_passes(
    occupancy: HouseFact | None, alarm: HouseFact | None, *, alarm_bound: bool
) -> bool:
    return (
        occupancy is not None
        and occupancy.how.available
        and occupancy.value == "present"
        and (
            not alarm_bound
            or (alarm is not None and alarm.how.available and alarm.value == "disarmed")
        )
    )


def ambient_dark_producer_failure(
    rule: FusionRule, sensors: Iterable[SensorDefinition]
) -> str | None:
    """Return the failed producer requirement, or None for a valid producer."""
    strategy = rule.strategy
    if not isinstance(strategy, FormulaStrategy) or strategy.formula_id != _HYSTERESIS:
        return "strategy"
    configuration = cast(Mapping[str, object], strategy.configuration)
    if configuration["direction"] != AMBIENT_DARK_PARAMETERS["direction"]:
        return "direction"
    source = (rule.inputs[0].fact_type, rule.inputs[0].where)
    sensor = any((item.fact_type, item.where) == source for item in sensors)
    unit = configuration["source_unit"]
    if not sensor or not (unit == "lx" or (source == _SOLAR_ELEVATION and unit == "rad")):
        return "source"
    return None


def validate_ambient_dark_binding(
    binding: Mapping[str, object],
    path: str,
    subject: Location,
    registry: RegistryCandidate,
) -> None:
    """Stage `ambient_dark` v1 against the exact hysteresis producer it names.

    The caller has decoded the binding list; a non-string fact type finds no producer.
    """
    if binding.keys() != _AMBIENT_DARK_FIELDS:
        raise StagingFailure("invalid_value", path, "ambient_dark binding has unexpected fields")
    if binding["version"] != AMBIENT_DARK_BINDING_VERSION:
        raise StagingFailure("invalid_value", f"{path}/version", "ambient_dark needs version 1")
    fact_type = binding["fact_type"]
    where = binding_location(binding["where"], f"{path}/where")
    if subject.scope != "room":
        raise StagingFailure("invalid_value", path, "ambient_dark is legal only for a Room subject")
    if not (
        where == subject
        or where.scope == "casa"
        or (
            where.scope == "zone"
            and where.zone_id in registry.zones.by_id
            and subject.room_id in registry.zones.by_id[cast(str, where.zone_id)].room_ids
        )
    ):
        raise StagingFailure(
            "invalid_value",
            f"{path}/where",
            "ambient_dark Location must be the subject Room, a Zone containing it or casa",
        )
    rule = next(
        (
            item
            for item in registry.fusions.rules
            if (item.produces, item.where) == (fact_type, where)
        ),
        None,
    )
    if rule is None:
        raise StagingFailure(
            "unknown_reference",
            f"{path}/fact_type",
            "ambient_dark needs a staged Fusion output",
            {"reference_kind": "fusion_rule"},
        )
    failure = ambient_dark_producer_failure(rule, registry.sensors.sensors)
    if failure == "strategy":
        raise StagingFailure(
            "invalid_value",
            f"{path}/fact_type",
            "ambient_dark needs a hysteresis condition",
        )
    if failure == "direction":
        raise StagingFailure(
            "invalid_value", f"{path}/fact_type", "ambient_dark needs direction below"
        )
    if failure == "source":
        raise StagingFailure(
            "invalid_value",
            f"{path}/fact_type",
            "ambient_dark needs an lx Sensor or the solar elevation Sensor",
        )


def ambient_dark_key(binding: Mapping[str, object]) -> FactIdentityKey:
    return state_identity_key(
        cast(str, binding["fact_type"]), binding_location(binding["where"], "/where")
    )


def ambient_dark_passes(fact: HouseFact | None) -> bool:
    """Pure evaluator: only an available exact `True` (dark) passes."""
    return fact is not None and fact.how.available and fact.value is True


def validate_quiet_hours_binding(
    binding: Mapping[str, object], path: str, registry: RegistryCandidate
) -> None:
    """Require the current boolean casa claim of a staged Layer-2 producer."""
    if binding.keys() != _AMBIENT_DARK_FIELDS:
        raise StagingFailure("invalid_value", path, "quiet_hours.v1 binding has unexpected fields")
    if binding["version"] != "1":
        raise StagingFailure("invalid_value", f"{path}/version", "quiet_hours.v1 needs version 1")
    if binding["fact_type"] != QUIET_HOURS_FACT_TYPE:
        raise StagingFailure(
            "invalid_value",
            f"{path}/fact_type",
            "quiet_hours.v1 needs quiet_hours.active",
        )
    where = binding_location(binding["where"], f"{path}/where")
    if where != QUIET_HOURS_WHERE:
        raise StagingFailure("invalid_value", f"{path}/where", "quiet_hours.v1 needs casa")
    claim = (QUIET_HOURS_FACT_TYPE, QUIET_HOURS_WHERE)
    contract = registry.fusions.value_contracts.get(claim)
    if contract is None:
        contract = registry.sensors.value_contracts.get(claim)
    if contract is None:
        raise StagingFailure(
            "unknown_reference",
            f"{path}/fact_type",
            "quiet_hours.v1 needs a staged Layer-2 producer",
            {"reference_kind": "state_producer"},
        )
    if contract != QUIET_HOURS_CONTRACT:
        raise StagingFailure(
            "invalid_value",
            f"{path}/fact_type",
            "quiet_hours.v1 needs a boolean producer",
        )


def quiet_hours_key(binding: Mapping[str, object]) -> FactIdentityKey:
    return state_identity_key(QUIET_HOURS_FACT_TYPE, QUIET_HOURS_WHERE)


def quiet_hours_passes(fact: HouseFact | None) -> bool:
    """Only an available exact False permits action."""
    return fact is not None and fact.how.available and fact.value is False


def validate_weather_binding(
    binding: Mapping[str, object],
    path: str,
    capability_id: str,
    registry: RegistryCandidate,
) -> None:
    """Validate the reading or fixed hazard state against its staged producer."""
    kind = binding.get("kind")
    fields = _AMBIENT_DARK_FIELDS | {"kind"}
    if kind == "reading":
        fields |= {"unit", "limit"}
    if binding.keys() != fields:
        raise StagingFailure(
            "required" if fields - binding.keys() else "invalid_value",
            path,
            "Weather binding fields are invalid",
        )
    if binding["version"] != "1":
        raise StagingFailure("invalid_value", f"{path}/version", "Weather binding needs version 1")
    where = binding_location(binding["where"], f"{path}/where")
    if where != QUIET_HOURS_WHERE:
        raise StagingFailure("invalid_value", f"{path}/where", "Weather guard needs casa")
    claim = (cast(str, binding["fact_type"]), where)
    if kind == "reading":
        sensor = next(
            (item for item in registry.sensors.sensors if (item.fact_type, item.where) == claim),
            None,
        )
        if sensor is None:
            raise StagingFailure(
                "unknown_reference",
                f"{path}/fact_type",
                "Reading needs a staged Sensor",
                {"reference_kind": "state_producer"},
            )
        if not qualifying_weather_sensor(sensor, capability_id):
            raise StagingFailure(
                "invalid_value",
                f"{path}/fact_type",
                "Reading needs a casa measurement Sensor of the matching slot",
            )
        contract = registry.sensors.value_contracts[claim]
        if contract.kind != "numeric":
            raise StagingFailure("invalid_value", f"{path}/unit", "Reading needs a numeric Sensor")
        if binding["unit"] != contract.canonical_unit:
            raise StagingFailure(
                "invalid_value",
                f"{path}/unit",
                "Reading unit must equal Sensor canonical unit",
            )
        limit = binding["limit"]
        if not positive_finite_limit(limit):
            raise StagingFailure(
                "invalid_value",
                f"{path}/limit",
                "Reading limit must be finite and positive",
            )
        return
    if kind != "hazard_state":
        raise StagingFailure("invalid_value", f"{path}/kind", "Unknown weather binding shape")
    if binding["fact_type"] != WEATHER_HAZARD_FACT_TYPES[capability_id]:
        raise StagingFailure(
            "invalid_value",
            f"{path}/fact_type",
            "Hazard binding needs its fixed fact type",
        )
    hazard_contract = registry.sensors.value_contracts.get(claim)
    if hazard_contract is None:
        hazard_contract = registry.fusions.value_contracts.get(claim)
    if hazard_contract is None:
        raise StagingFailure(
            "unknown_reference",
            f"{path}/fact_type",
            "Hazard needs a staged Layer-2 producer",
            {"reference_kind": "state_producer"},
        )
    if hazard_contract != QUIET_HOURS_CONTRACT:
        raise StagingFailure(
            "invalid_value", f"{path}/fact_type", "Hazard needs a boolean producer"
        )


def weather_key(binding: Mapping[str, object]) -> FactIdentityKey:
    return state_identity_key(cast(str, binding["fact_type"]), QUIET_HOURS_WHERE)


def positive_finite_limit(value: object) -> bool:
    if not isinstance(value, (int, float)):
        return False
    if isinstance(value, bool):
        return False
    try:
        if not isfinite(value):
            return False
    except OverflowError:
        return False
    return value > 0


def weather_passes(fact: HouseFact | None, limit: float | None) -> bool:
    if fact is None:
        return False
    if not fact.how.available:
        return False
    if limit is None:
        return fact.value is False
    value = fact.value
    if not isinstance(value, (int, float)):
        return False
    if isinstance(value, bool):
        return False
    if not isfinite(value):
        return False
    return value < limit
