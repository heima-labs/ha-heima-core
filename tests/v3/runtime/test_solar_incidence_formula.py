"""Solar Formula staging freezes one opening and keeps geometry distinct from irradiance."""

from math import pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.formula_registry import (
    CoreFormulaRegistry,
    InheritedFormulaResult,
    StagedFormulaInput,
    evaluate_formula_result,
)
from custom_components.heima.v3.runtime.formula_topology_view import freeze_formula_topology
from custom_components.heima.v3.runtime.fusion_staging import (
    FactRef,
    FormulaStrategy,
    FusionRule,
    stage_fusion_candidates,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.solar_incidence_formula import (
    compile_solar_incidence_configuration,
    compute_solar_incidence,
    declare_solar_incidence_output,
    register_solar_incidence_formula,
    validate_solar_incidence_binding,
)
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

CASA = Location("casa")
ROOM = Location("room", room_id="living")
RAD = FactValueContract("numeric", canonical_unit="rad")
WATTS = FactValueContract("numeric", canonical_unit="W/m²")
ROOMS = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})


def _topology(orientation="south", *, extra=False):
    openings = [Opening("window", "living", "window", orientation)]
    if extra:
        openings.append(Opening("other", "living", "window", "north"))
    return freeze_formula_topology(stage_topology(tuple(openings), rooms=ROOMS))


def _binding(mode="geometry_proxy", *, topology=None, room=ROOM, angle_unit=RAD):
    payload = {"opening_id": "window", "solar_binding_id": "shade", "mode": mode}
    configuration = compile_solar_incidence_configuration(payload)
    refs = [FactRef("external.solar_elevation", CASA), FactRef("external.solar_azimuth", CASA)]
    contracts = [angle_unit, RAD]
    if mode == "incident_irradiance":
        refs.extend((FactRef("external.direct_normal", CASA), FactRef("external.diffuse", CASA)))
        contracts.extend((WATTS, WATTS))
    claim = (
        "environment.solar_incidence_proxy."
        if mode == "geometry_proxy"
        else "environment.incident_solar_exposure."
    ) + "shade"
    rule = FusionRule(
        "solar",
        tuple(refs),
        FormulaStrategy("environment.solar_incidence.v1", payload),
        claim,
        room,
    )
    inputs = tuple(
        StagedFormulaInput(contract, "sensor", f"s{i}") for i, contract in enumerate(contracts)
    )
    return rule, configuration, inputs, topology or _topology()


def _fact(value, confidence=0.8, *, available=True):
    return build_house_fact(
        fact_type="lab.value",
        value=value if available else None,
        where=CASA,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", "source", correlation_id="cycle"),
        confidence=confidence if available else None,
        available=available,
    ).fact


def test_solar_modes_declare_distinct_units_and_freeze_one_opening():
    for mode, unit in (("geometry_proxy", "1"), ("incident_irradiance", "W/m²")):
        rule, configuration, inputs, topology = _binding(mode)
        expected = FactValueContract("numeric", canonical_unit=unit)
        assert (
            declare_solar_incidence_output(configuration, tuple(i.contract for i in inputs))
            == expected
        )
        plan = validate_solar_incidence_binding(
            rule, rule.strategy, configuration, inputs, topology
        )
        assert plan.output_contract == expected
        assert plan.configuration.opening_orientation_radians == pi
        assert plan.configuration.opening_fingerprint == topology.opening("window").fingerprint
        assert plan == validate_solar_incidence_binding(
            rule, rule.strategy, configuration, inputs, _topology(extra=True)
        )


def test_opening_orientation_changes_resolved_plan_and_proxy():
    rule, configuration, inputs, south = _binding()
    north = _topology("north")
    south_plan = validate_solar_incidence_binding(rule, rule.strategy, configuration, inputs, south)
    north_plan = validate_solar_incidence_binding(rule, rule.strategy, configuration, inputs, north)
    assert south_plan != north_plan
    assert (
        south_plan.configuration.opening_fingerprint != north_plan.configuration.opening_fingerprint
    )
    facts = (_fact(pi / 4), _fact(pi))
    assert compute_solar_incidence(facts, south_plan.configuration).value > 0
    assert compute_solar_incidence(facts, north_plan.configuration).value == 0


def test_fusion_candidate_fingerprints_only_the_selected_opening_geometry():
    units = build_core_unit_conversion_registry(frozenset({"rad"}), ())
    unit = stage_quantitative_unit_contract(
        source_unit="rad",
        canonical_unit="rad",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=units,
    )
    sensors = tuple(
        SensorDefinition(
            stage_sensor_input(
                StagedSensorRead(sensor_id, StateReadBinding(f"sensor.{sensor_id}")),
                NumericInterpretation(),
                unit_contract=unit,
                expected_unit="rad",
                staged_source_unit="rad",
            ),
            CASA,
            fact_type,
        )
        for sensor_id, fact_type in (
            ("elevation", "external.solar_elevation"),
            ("azimuth", "external.solar_azimuth"),
        )
    )
    rooms = ROOMS
    zones = stage_zones((), (), rooms=rooms)
    rule, _, _, _ = _binding()

    def fingerprint(orientation, *, extra=False):
        topology = stage_topology(
            (Opening("window", "living", "window", orientation),)
            + ((Opening("other", "living", "window", "north"),) if extra else ()),
            rooms=rooms,
        )
        staged_sensors = stage_sensor_candidates(
            sensors, rooms=rooms, zones=zones, topology=topology
        )
        return stage_fusion_candidates(
            (rule,),
            sensors=staged_sensors,
            rooms=rooms,
            zones=zones,
            topology=topology,
            formulas=build_core_formula_registry(),
        ).semantic_fingerprints["solar"]

    south = fingerprint("south")
    assert south != fingerprint("north")
    assert south == fingerprint("south", extra=True)
    assert south == fingerprint("south")


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"opening_id": "window", "solar_binding_id": "shade", "mode": "unknown"},
        {"opening_id": "window", "solar_binding_id": "shade", "mode": "geometry_proxy", "extra": 1},
    ],
)
def test_solar_configuration_rejects_nonclosed_shape(payload):
    with pytest.raises(ValueError):
        compile_solar_incidence_configuration(payload)


def test_solar_binding_rejects_missing_orientation_wrong_room_and_wrong_unit():
    rule, config, inputs, _ = _binding()
    for invalid in (
        (rule, inputs, _topology(None)),
        (*_binding(room=CASA)[:1], inputs, _topology()),
        (rule, _binding(angle_unit=WATTS)[2], _topology()),
    ):
        with pytest.raises(ValueError):
            validate_solar_incidence_binding(
                invalid[0], invalid[0].strategy, config, invalid[1], invalid[2]
            )


@pytest.mark.parametrize(
    "elevation, expected",
    [
        (-0.001, 0.0),
        (0.0, 0.0),
        (0.001, pytest.approx(0.9999995)),
    ],
)
def test_direct_component_horizon_boundary(elevation, expected):
    rule, config, inputs, topology = _binding()
    plan = validate_solar_incidence_binding(rule, rule.strategy, config, inputs, topology)
    result = compute_solar_incidence((_fact(elevation), _fact(pi)), plan.configuration)
    assert result == InheritedFormulaResult(expected, 0)


def test_irradiance_adds_diffuse_and_inherits_lowest_input_confidence():
    rule, config, inputs, topology = _binding("incident_irradiance")
    plan = validate_solar_incidence_binding(rule, rule.strategy, config, inputs, topology)
    facts = (_fact(pi / 3), _fact(pi), _fact(600, 0.5), _fact(40, 0.9))
    result = compute_solar_incidence(facts, plan.configuration)
    assert result is not None and result.value == pytest.approx(340.0)
    assert result.confidence_input_index == 2
    registry = CoreFormulaRegistry()
    register_solar_incidence_formula(registry)
    formula = registry.freeze()["environment.solar_incidence.v1"]
    assert evaluate_formula_result(formula, facts, plan).value == pytest.approx(340.0)
    assert (
        compute_solar_incidence(
            (facts[0], facts[1], _fact(None, available=False), facts[3]), plan.configuration
        )
        is None
    )


@pytest.mark.parametrize("missing_index", [0, 1, 2, 3])
def test_each_required_irradiance_input_independently_controls_availability(missing_index):
    rule, config, inputs, topology = _binding("incident_irradiance")
    plan = validate_solar_incidence_binding(rule, rule.strategy, config, inputs, topology)
    facts = [_fact(pi / 3), _fact(pi), _fact(600), _fact(40)]
    assert compute_solar_incidence(facts, plan.configuration) is not None
    facts[missing_index] = _fact(None, available=False)
    assert compute_solar_incidence(facts, plan.configuration) is None


@given(st.floats(min_value=-pi / 2, max_value=0, allow_nan=False, allow_infinity=False))
@settings(max_examples=30)
def test_property_below_horizon_has_zero_geometric_direct_component(elevation):
    rule, config, inputs, topology = _binding()
    plan = validate_solar_incidence_binding(rule, rule.strategy, config, inputs, topology)
    assert compute_solar_incidence(
        (_fact(elevation), _fact(pi)), plan.configuration
    ) == InheritedFormulaResult(0.0, 0)
