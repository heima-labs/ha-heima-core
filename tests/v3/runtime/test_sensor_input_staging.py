"""A Sensor read path and interpretation must be staged together."""

from dataclasses import dataclass

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    Bucket,
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input


def _unit(authority="ha_state_metadata"):
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    return stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority=authority,
        conversion_ref=None,
        registry=registry,
    )


def _read(binding):
    return StagedSensorRead("temperature", binding)


def _calendar():
    return stage_calendar_interpretation(
        stage_keyword_classifier({"holiday": ["holiday"]}, ["holiday"])
    )


def test_state_mapping_and_attribute_mapping_preserve_categorical_fallback():
    interpretation = stage_mapping_interpretation({"on": "active"}, default="idle")
    for binding in (StateReadBinding("sensor.one"), AttributeReadBinding("sensor.one", "mode")):
        staged = stage_sensor_input(_read(binding), interpretation)
        result = staged.decode("unmapped")
        assert result.available is True
        assert result.value is not None
        assert result.value.value == "idle"


def test_numeric_state_stages_only_with_matching_ha_unit_and_gates_live_drift():
    staged = stage_sensor_input(
        _read(StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=_unit(),
        expected_unit="°C",
        staged_source_unit="°C",
    )
    assert staged.check_live_source_unit("°C") is True
    assert staged.check_live_source_unit("°F") is False
    assert staged.check_live_source_unit(None) is False
    assert staged.decode("20.5").value == 20.5


@pytest.mark.parametrize("staged_unit", [None, "°F", 10])
def test_numeric_state_rejects_missing_or_changed_unit_during_staging(staged_unit):
    with pytest.raises(ValueError, match="must match"):
        stage_sensor_input(
            _read(StateReadBinding("sensor.temperature")),
            NumericInterpretation(),
            unit_contract=_unit(),
            expected_unit="°C",
            staged_source_unit=staged_unit,
        )


def test_numeric_state_rejects_wrong_declared_expectation_even_if_ha_matches_it():
    with pytest.raises(ValueError, match="must match"):
        stage_sensor_input(
            _read(StateReadBinding("sensor.temperature")),
            NumericInterpretation(),
            unit_contract=_unit(),
            expected_unit="°F",
            staged_source_unit="°F",
        )


def test_declared_attribute_contract_ignores_unrelated_entity_unit_metadata():
    staged = stage_sensor_input(
        _read(AttributeReadBinding("climate.room", "current_temperature")),
        stage_bucket_interpretation((Bucket("cold", 20), Bucket("warm", None))),
        unit_contract=_unit("declared_attribute_contract"),
        staged_source_unit="°F",
    )
    assert staged.check_live_source_unit("°F") is True
    assert staged.decode("20").value == "cold"


@pytest.mark.parametrize(
    ("binding", "authority", "message"),
    [
        (AttributeReadBinding("climate.room", "temperature"), "ha_state_metadata", "state binding"),
        (
            StateReadBinding("sensor.temperature"),
            "declared_attribute_contract",
            "attribute binding",
        ),
    ],
)
def test_quantitative_source_authority_requires_its_exact_binding_shape(
    binding, authority, message
):
    with pytest.raises(ValueError, match=message):
        stage_sensor_input(_read(binding), NumericInterpretation(), unit_contract=_unit(authority))


@pytest.mark.parametrize(
    ("binding", "interpretation", "message"),
    [
        (
            CalendarWindowReadBinding("calendar.home"),
            stage_mapping_interpretation({"on": True}),
            "Calendar",
        ),
        (StateReadBinding("sensor.one"), _calendar(), "State or attribute"),
        (AttributeReadBinding("sensor.one", "value"), _calendar(), "State or attribute"),
    ],
)
def test_incompatible_binding_interpretation_is_rejected(binding, interpretation, message):
    with pytest.raises(ValueError, match=message):
        stage_sensor_input(_read(binding), interpretation)


def test_calendar_binding_and_interpretation_are_accepted_together():
    staged = stage_sensor_input(_read(CalendarWindowReadBinding("calendar.home")), _calendar())
    assert staged.decode(()).available is False
    with pytest.raises(ValueError, match="no source unit"):
        stage_sensor_input(
            _read(CalendarWindowReadBinding("calendar.home")), _calendar(), expected_unit="°C"
        )


def test_quantitative_contract_presence_changes_acceptance_independently_of_interpretation():
    state = _read(StateReadBinding("sensor.one"))
    mapping = stage_mapping_interpretation({"on": True})
    assert stage_sensor_input(state, mapping).unit_contract is None
    assert (
        stage_sensor_input(
            state,
            NumericInterpretation(),
            unit_contract=_unit(),
            expected_unit="°C",
            staged_source_unit="°C",
        ).unit_contract
        is not None
    )
    with pytest.raises(ValueError, match="Only quantitative"):
        stage_sensor_input(state, mapping, unit_contract=_unit())
    with pytest.raises(ValueError, match="Only quantitative"):
        stage_sensor_input(state, NumericInterpretation())


def test_ha_reader_checks_current_unit_before_numeric_interpretation():
    @dataclass
    class FakeState:
        state: str
        attributes: dict[str, object]

    class FakeStates:
        def __init__(self):
            self.current = FakeState("20", {"unit_of_measurement": "°C"})

        def get(self, _entity_id):
            return self.current

    states = FakeStates()
    staged = stage_sensor_input(
        _read(StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=_unit(),
        expected_unit="°C",
        staged_source_unit="°C",
    )
    values = []
    reader = HABindingReader(
        states,
        lambda _sensor, raw: values.append(staged.decode(raw).value) or True,
        check_state_source=lambda _sensor, state: staged.check_live_source_unit(
            state.attributes.get("unit_of_measurement")
        ),
    )
    assert reader.read_sensor(staged.read) is True
    assert values == [20.0]
    states.current = FakeState("68", {"unit_of_measurement": "°F"})
    assert reader.read_sensor(staged.read) is False
    assert values == [20.0]
    states.current = FakeState("68", {})
    assert reader.read_sensor(staged.read) is False
    assert values == [20.0]


def test_ha_source_check_must_return_a_boolean():
    class States:
        def get(self, _entity_id):
            class State:
                state = "20"
                attributes = {"unit_of_measurement": "°C"}

            return State()

    reader = HABindingReader(States(), lambda *_: True, check_state_source=lambda *_: 1)
    with pytest.raises(TypeError, match="boolean"):
        reader.read_sensor(_read(StateReadBinding("sensor.temperature")))


@given(live_unit=st.sampled_from(["°C", "°F", "", None, 1, True]))
@settings(max_examples=6)
def test_property_live_quantitative_unit_gate_accepts_only_exact_registered_unit(live_unit):
    staged = stage_sensor_input(
        _read(StateReadBinding("sensor.temperature")),
        NumericInterpretation(),
        unit_contract=_unit(),
        expected_unit="°C",
        staged_source_unit="°C",
    )
    assert staged.check_live_source_unit(live_unit) is (live_unit == "°C")
