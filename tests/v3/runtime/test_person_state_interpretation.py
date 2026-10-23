"""HA person state has an open zone namespace but closed unavailable states."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.person_state_interpretation import (
    PersonStateInterpretation,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input


@pytest.mark.parametrize(
    ("state", "available", "value"),
    [
        ("home", True, True),
        ("not_home", True, False),
        ("office", True, False),
        ("unknown", False, None),
        ("unavailable", False, None),
    ],
)
def test_person_state_decision_table(state, available, value):
    result = PersonStateInterpretation().decode(state)
    assert result.available is available
    assert (result.value.value if result.value is not None else None) is value
    assert result.diagnostic is None


@pytest.mark.parametrize("raw", [None, True, 1, b"home", ["home"]])
def test_non_string_person_state_is_unavailable_with_diagnostic(raw):
    result = PersonStateInterpretation().decode(raw)
    assert (result.available, result.value, result.diagnostic) == (
        False,
        None,
        "invalid_raw_type",
    )


@given(st.text().filter(lambda value: value not in ("home", "unknown", "unavailable")))
def test_any_other_zone_or_not_home_is_away(value):
    result = PersonStateInterpretation().decode(value)
    assert result.available is True
    assert result.value is not None and result.value.value is False


def test_person_state_input_requires_a_state_binding():
    interpretation = PersonStateInterpretation()
    staged = stage_sensor_input(
        StagedSensorRead("p1", StateReadBinding("person.alex")), interpretation
    )
    assert staged.decode("gym").value is not None
    assert staged.decode("unknown").available is False
    with pytest.raises(ValueError, match="state binding"):
        stage_sensor_input(
            StagedSensorRead("p1", AttributeReadBinding("person.alex", "state")),
            interpretation,
        )
