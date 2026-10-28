"""Core solar-incidence Formula with staging-frozen opening geometry."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import cos, isfinite, pi
from typing import Literal, cast

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.house_facts import HouseFact
from ..contracts.location import Location
from .formula_registry import (
    CoreFormulaRegistry,
    InheritedFormulaResult,
    RegisteredFormula,
    ResolvedFormulaPlan,
    StagedFormulaInput,
)
from .formula_topology_view import FrozenTopologyView
from .fusion_staging import FormulaStrategy, FusionRule

type SolarMode = Literal["geometry_proxy", "incident_irradiance"]

_COMPASS_AZIMUTH_VERSION = "1"
_COMPASS_AZIMUTH = {
    "north": 0.0,
    "northeast": pi / 4,
    "east": pi / 2,
    "southeast": 3 * pi / 4,
    "south": pi,
    "southwest": 5 * pi / 4,
    "west": 3 * pi / 2,
    "northwest": 7 * pi / 4,
}
_RAD = FactValueContract("numeric", canonical_unit="rad")
_IRRADIANCE = FactValueContract("numeric", canonical_unit="W/m²")


@dataclass(frozen=True, slots=True)
class SolarIncidenceConfiguration:
    opening_id: str
    solar_binding_id: str
    mode: SolarMode


@dataclass(frozen=True, slots=True)
class ResolvedSolarIncidencePlan:
    opening_id: str
    solar_binding_id: str
    mode: SolarMode
    room_id: str
    opening_orientation_radians: float
    compass_azimuth_version: str
    opening_fingerprint: str


def compile_solar_incidence_configuration(
    payload: Mapping[str, object] | None,
) -> SolarIncidenceConfiguration:
    if not isinstance(payload, Mapping) or set(payload) != {
        "opening_id",
        "solar_binding_id",
        "mode",
    }:
        raise ValueError("Solar incidence needs exactly opening_id, solar_binding_id and mode")
    opening_id = payload["opening_id"]
    binding_id = payload["solar_binding_id"]
    mode = payload["mode"]
    if any(type(value) is not str or not value for value in (opening_id, binding_id)):
        raise ValueError("Solar incidence ids must be nonempty strings")
    if type(mode) is not str or mode not in ("geometry_proxy", "incident_irradiance"):
        raise ValueError("Solar incidence has an unknown mode")
    return SolarIncidenceConfiguration(
        cast(str, opening_id), cast(str, binding_id), cast(SolarMode, mode)
    )


def declare_solar_incidence_output(
    compiled: object, partial_contracts: tuple[FactValueContract | None, ...]
) -> FactValueContract:
    if type(compiled) is not SolarIncidenceConfiguration:
        raise TypeError("Solar incidence needs its compiled configuration")
    expected = (
        (_RAD, _RAD)
        if compiled.mode == "geometry_proxy"
        else (_RAD, _RAD, _IRRADIANCE, _IRRADIANCE)
    )
    if partial_contracts != expected:
        raise ValueError("Solar incidence needs ordered canonical angle and irradiance contracts")
    return FactValueContract(
        "numeric", canonical_unit="1" if compiled.mode == "geometry_proxy" else "W/m²"
    )


def validate_solar_incidence_binding(
    rule: FusionRule,
    strategy: FormulaStrategy,
    compiled: object,
    inputs: tuple[StagedFormulaInput, ...],
    topology: FrozenTopologyView,
) -> ResolvedFormulaPlan:
    if (
        type(rule) is not FusionRule
        or type(strategy) is not FormulaStrategy
        or strategy.formula_id != "environment.solar_incidence.v1"
        or type(compiled) is not SolarIncidenceConfiguration
        or type(topology) is not FrozenTopologyView
    ):
        raise TypeError("Solar incidence needs a staged core Formula binding")
    expected_count = 2 if compiled.mode == "geometry_proxy" else 4
    if (
        type(inputs) is not tuple
        or len(inputs) != expected_count
        or len(rule.inputs) != expected_count
    ):
        raise ValueError("Solar incidence has the wrong input count")
    if any(type(item) is not StagedFormulaInput for item in inputs):
        raise TypeError("Solar incidence needs staged Formula inputs")
    opening = topology.opening(compiled.opening_id)
    if opening.orientation is None:
        raise ValueError("Solar incidence opening needs an orientation")
    expected_claim = (
        "environment.solar_incidence_proxy."
        if compiled.mode == "geometry_proxy"
        else "environment.incident_solar_exposure."
    ) + compiled.solar_binding_id
    if rule.produces != expected_claim or rule.where != Location("room", room_id=opening.room_id):
        raise ValueError("Solar incidence output must name its opening's room and stable binding")
    for index, (ref, item) in enumerate(zip(rule.inputs, inputs, strict=True)):
        if ref.previous_cycle or item.contract != (_RAD if index < 2 else _IRRADIANCE):
            raise ValueError("Solar incidence needs current inputs in canonical units")
        if index < 2 and (
            ref.fact_type != ("external.solar_elevation", "external.solar_azimuth")[index]
            or ref.where != Location("casa")
        ):
            raise ValueError("Solar incidence needs ordered casa solar angles")
    plan = ResolvedSolarIncidencePlan(
        opening.opening_id,
        compiled.solar_binding_id,
        compiled.mode,
        opening.room_id,
        _COMPASS_AZIMUTH[opening.orientation],
        _COMPASS_AZIMUTH_VERSION,
        opening.fingerprint,
    )
    return ResolvedFormulaPlan(
        plan, declare_solar_incidence_output(compiled, tuple(item.contract for item in inputs))
    )


def _number(fact: HouseFact) -> float | None:
    if not fact.how.available or type(fact.value) not in (int, float):
        return None
    try:
        number = float(cast(int | float, fact.value))
    except OverflowError:
        return None
    return number if isfinite(number) else None


def compute_solar_incidence(
    facts: Sequence[HouseFact], configuration: object
) -> InheritedFormulaResult | None:
    if type(configuration) is not ResolvedSolarIncidencePlan:
        raise TypeError("Solar incidence needs its resolved opening plan")
    if len(facts) != (2 if configuration.mode == "geometry_proxy" else 4):
        raise ValueError("Solar incidence needs its exact staged inputs")
    values = tuple(_number(fact) for fact in facts)
    if any(value is None for value in values):
        return None
    elevation, azimuth = values[:2]
    assert elevation is not None and azimuth is not None
    if not -pi / 2 <= elevation <= pi / 2 or not 0 <= azimuth <= 2 * pi:
        return None
    proxy = (
        0.0
        if elevation <= 0
        else max(0.0, cos(elevation) * cos(azimuth - configuration.opening_orientation_radians))
    )
    if configuration.mode == "geometry_proxy":
        result = proxy
    else:
        direct, diffuse = values[2:]
        assert direct is not None and diffuse is not None
        if direct < 0 or diffuse < 0:
            return None
        result = direct * proxy + diffuse
    if not isfinite(result):
        return None
    confidences = tuple(fact.how.confidence for fact in facts)
    if any(confidence is None for confidence in confidences):
        return None
    return InheritedFormulaResult(
        result, min(range(len(facts)), key=lambda i: cast(float, confidences[i]))
    )


def register_solar_incidence_formula(registry: CoreFormulaRegistry) -> None:
    registry.register(
        RegisteredFormula(
            "environment.solar_incidence.v1",
            "1",
            2,
            "inherit_input",
            compile_solar_incidence_configuration,
            declare_solar_incidence_output,
            validate_solar_incidence_binding,
            compute_solar_incidence,
        )
    )
