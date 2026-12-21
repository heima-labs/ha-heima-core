"""CA4-153 numeric Formula binding uses staged input value contracts."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.formula_registry import (
    ResolvedFormulaPlan,
    StagedFormulaInput,
)
from custom_components.heima.v3.runtime.formula_topology_view import freeze_formula_topology
from custom_components.heima.v3.runtime.fusion_staging import FactRef, FormulaStrategy, FusionRule
from custom_components.heima.v3.runtime.numeric_formula_binding import (
    DifferenceConfiguration,
    HysteresisConfiguration,
    compile_numeric_difference,
    compile_numeric_hysteresis,
    declare_numeric_difference_output,
    declare_numeric_hysteresis_output,
    validate_numeric_difference,
    validate_numeric_hysteresis,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from tests.v3.support.room_builders import stage_test_rooms

ROOM = Location("room", room_id="living")
OUTDOOR = Location("casa")
CELSIUS = FactValueContract("numeric", canonical_unit="°C")
PERCENT = FactValueContract("numeric", canonical_unit="%")
BOOLEAN = FactValueContract("boolean")
_ROOMS = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
TOPOLOGY = freeze_formula_topology(stage_topology((), rooms=_ROOMS))


def _inputs(contracts):
    return tuple(
        StagedFormulaInput(contract, "sensor", f"source-{index}")
        for index, contract in enumerate(contracts)
    )


def test_numeric_formulas_declare_output_before_self_binding_validation():
    difference = compile_numeric_difference({"source_unit": "°C"})
    hysteresis = compile_numeric_hysteresis(
        {"source_unit": "°C", "direction": "above", "entry_threshold": 30, "exit_threshold": 25}
    )
    assert declare_numeric_difference_output(difference, (CELSIUS, CELSIUS)) == CELSIUS
    assert declare_numeric_hysteresis_output(hysteresis, (CELSIUS, None)) == BOOLEAN
    with pytest.raises(StagingFailure) as caught:
        declare_numeric_hysteresis_output(hysteresis, (CELSIUS, BOOLEAN))
    assert (caught.value.code, caught.value.field_path, caught.value.params) == (
        "invalid_value",
        "/inputs/1/previous_cycle",
        {},
    )


def _failure(function, expected, *args):
    with pytest.raises(StagingFailure) as caught:
        function(*args)
    assert (caught.value.code, caught.value.field_path, caught.value.params) == expected


def _difference(inputs=None, where=ROOM):
    refs = inputs or (FactRef("temperature.indoor", ROOM), FactRef("temperature.outdoor", OUTDOOR))
    return FusionRule(
        "temperature_delta",
        refs,
        FormulaStrategy("numeric.difference.v1"),
        "temperature.delta",
        where,
    )


def _hysteresis(inputs=None, where=ROOM):
    refs = inputs or (FactRef("temperature.delta", ROOM), FactRef("heating.hot", ROOM, True))
    return FusionRule(
        "hot",
        refs,
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        "heating.hot",
        where,
    )


@pytest.mark.parametrize(
    "declarer, compiled, contracts, expected",
    [
        (
            declare_numeric_difference_output,
            DifferenceConfiguration("°C"),
            (CELSIUS,),
            ("required", "/inputs", {}),
        ),
        (
            declare_numeric_difference_output,
            DifferenceConfiguration("°C"),
            (CELSIUS, CELSIUS, CELSIUS),
            ("out_of_range", "/inputs", {"max": 2}),
        ),
        (
            declare_numeric_difference_output,
            DifferenceConfiguration("°C"),
            (CELSIUS, None),
            ("invalid_value", "/inputs/1/previous_cycle", {}),
        ),
        (
            declare_numeric_hysteresis_output,
            HysteresisConfiguration("°C", "above", 30, 25),
            (CELSIUS,),
            ("required", "/inputs", {}),
        ),
        (
            declare_numeric_hysteresis_output,
            HysteresisConfiguration("°C", "above", 30, 25),
            (CELSIUS, None, CELSIUS),
            ("out_of_range", "/inputs", {"max": 2}),
        ),
        (
            declare_numeric_hysteresis_output,
            HysteresisConfiguration("°C", "above", 30, 25),
            (None, None),
            ("invalid_value", "/inputs/0/previous_cycle", {}),
        ),
    ],
)
def test_numeric_declarers_report_input_shape(declarer, compiled, contracts, expected):
    _failure(declarer, expected, compiled, contracts)


def test_difference_uses_same_numeric_unit_and_minuend_location():
    compiled = compile_numeric_difference({"source_unit": "°C"})
    plan = validate_numeric_difference(
        _difference(),
        FormulaStrategy("numeric.difference.v1"),
        compiled,
        _inputs((CELSIUS, CELSIUS)),
        TOPOLOGY,
    )
    assert plan == ResolvedFormulaPlan(compiled, CELSIUS, destination_rule="first_input")
    _failure(
        validate_numeric_difference,
        ("invalid_value", "/inputs/1/fact_type", {}),
        _difference(),
        FormulaStrategy("numeric.difference.v1"),
        compiled,
        _inputs((CELSIUS, PERCENT)),
        TOPOLOGY,
    )
    _failure(
        validate_numeric_difference,
        ("invalid_value", "/where", {}),
        _difference(where=OUTDOOR),
        FormulaStrategy("numeric.difference.v1"),
        compiled,
        _inputs((CELSIUS, CELSIUS)),
        TOPOLOGY,
    )
    _failure(
        validate_numeric_difference,
        ("invalid_value", "/inputs/1/previous_cycle", {}),
        _difference(
            (FactRef("temperature.indoor", ROOM), FactRef("temperature.outdoor", OUTDOOR, True))
        ),
        FormulaStrategy("numeric.difference.v1"),
        compiled,
        _inputs((CELSIUS, CELSIUS)),
        TOPOLOGY,
    )


@pytest.mark.parametrize("direction, entry, exit", [("above", 400, 300), ("below", 300, 400)])
def test_hysteresis_declares_boolean_output_and_self_memory(direction, entry, exit):
    compiled = compile_numeric_hysteresis(
        {
            "source_unit": "°C",
            "direction": direction,
            "entry_threshold": entry,
            "exit_threshold": exit,
        }
    )
    plan = validate_numeric_hysteresis(
        _hysteresis(),
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        compiled,
        _inputs((CELSIUS, BOOLEAN)),
        TOPOLOGY,
    )
    assert plan.output_contract == BOOLEAN
    assert plan.permitted_previous_positions == frozenset({1})
    assert plan.destination_rule == "first_input"


@pytest.mark.parametrize(
    "contracts, path",
    [
        ((PERCENT, BOOLEAN), "/inputs/0/fact_type"),
        ((BOOLEAN, BOOLEAN), "/inputs/0/fact_type"),
        ((CELSIUS, CELSIUS), "/inputs/1/fact_type"),
    ],
)
def test_hysteresis_rejects_wrong_input_contracts(contracts, path):
    compiled = compile_numeric_hysteresis(
        {
            "source_unit": "°C",
            "direction": "above",
            "entry_threshold": 400,
            "exit_threshold": 300,
        }
    )
    _failure(
        validate_numeric_hysteresis,
        ("invalid_value", path, {}),
        _hysteresis(),
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        compiled,
        _inputs(contracts),
        TOPOLOGY,
    )


@pytest.mark.parametrize(
    "inputs, where, path",
    [
        (
            (FactRef("temperature.delta", ROOM), FactRef("heating.other", ROOM, True)),
            ROOM,
            "/inputs/1/fact_type",
        ),
        (
            (FactRef("temperature.delta", ROOM), FactRef("heating.hot", ROOM)),
            ROOM,
            "/inputs/1/previous_cycle",
        ),
        (
            (FactRef("temperature.delta", ROOM), FactRef("heating.hot", ROOM, True)),
            OUTDOOR,
            "/where",
        ),
        (
            (FactRef("temperature.delta", ROOM), FactRef("heating.hot", OUTDOOR, True)),
            ROOM,
            "/inputs/1/where",
        ),
        (
            (FactRef("temperature.delta", ROOM, True), FactRef("heating.hot", ROOM, True)),
            ROOM,
            "/inputs/0/previous_cycle",
        ),
    ],
)
def test_hysteresis_rejects_wrong_self_memory_or_location(inputs, where, path):
    compiled = compile_numeric_hysteresis(
        {
            "source_unit": "°C",
            "direction": "above",
            "entry_threshold": 400,
            "exit_threshold": 300,
        }
    )
    _failure(
        validate_numeric_hysteresis,
        ("invalid_value", path, {}),
        _hysteresis(inputs, where),
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        compiled,
        _inputs((CELSIUS, BOOLEAN)),
        TOPOLOGY,
    )


@pytest.mark.parametrize(
    "entry, exit",
    [(400, 400), (300, 400), (400, 401)],
)
def test_above_hysteresis_rejects_equal_or_reversed_thresholds(entry, exit):
    compiled = compile_numeric_hysteresis(
        {
            "source_unit": "°C",
            "direction": "above",
            "entry_threshold": entry,
            "exit_threshold": exit,
        }
    )
    _failure(
        validate_numeric_hysteresis,
        ("invalid_value", "/strategy/configuration/entry_threshold", {}),
        _hysteresis(),
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        compiled,
        _inputs((CELSIUS, BOOLEAN)),
        TOPOLOGY,
    )


@pytest.mark.parametrize("bad", [None, True, float("inf"), "400"])
def test_hysteresis_compiler_rejects_nonfinite_non_numeric_threshold(bad):
    with pytest.raises(ValueError, match="threshold"):
        compile_numeric_hysteresis(
            {
                "source_unit": "°C",
                "direction": "above",
                "entry_threshold": bad,
                "exit_threshold": 300,
            }
        )


def test_closed_numeric_configuration_rejects_extra_fields():
    with pytest.raises(ValueError, match="exactly source_unit"):
        compile_numeric_difference({"source_unit": "°C", "extra": 1})
    with pytest.raises(ValueError, match="wrong configuration fields"):
        compile_numeric_hysteresis({"source_unit": "°C"})


@given(st.integers(min_value=-1000, max_value=1000), st.integers(min_value=1, max_value=1000))
@settings(max_examples=20)
def test_property_strict_above_threshold_order_accepts(entry, gap):
    compiled = compile_numeric_hysteresis(
        {
            "source_unit": "°C",
            "direction": "above",
            "entry_threshold": entry,
            "exit_threshold": entry - gap,
        }
    )
    plan = validate_numeric_hysteresis(
        _hysteresis(),
        FormulaStrategy("numeric.hysteresis_condition.v1"),
        compiled,
        _inputs((CELSIUS, BOOLEAN)),
        TOPOLOGY,
    )
    assert plan.output_contract == BOOLEAN
