"""Layer-2 exact mapping and explicit fallback semantics."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader
from custom_components.heima.v3.contracts.payloads import (
    MAX_PAYLOAD_BYTES,
    PayloadValidationError,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    NO_DEFAULT,
    MappingInterpretation,
    NoDefault,
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)


def test_exact_key_takes_precedence_over_explicit_fallback():
    mapping = stage_mapping_interpretation({"on": True, "off": False}, default="idle")
    on = mapping.decode("on")
    assert on.available and on.value.value is True and on.diagnostic is None
    off = mapping.decode("off")
    assert off.available and off.value.value is False
    fallback = mapping.decode("other")
    assert fallback.available and fallback.value.value == "idle"


def test_no_default_differs_from_an_explicit_null_default():
    partial = stage_mapping_interpretation({})
    missing = partial.decode("other")
    assert (
        not missing.available and missing.value is None and missing.diagnostic is None
    )
    total = stage_mapping_interpretation({}, default=None)
    null_value = total.decode("other")
    assert null_value.available and null_value.value.value is None
    assert total.default is not NO_DEFAULT


@pytest.mark.parametrize("raw", [None, 1, True, 1.0, ["on"]])
def test_nonstring_raw_input_cannot_be_coerced_to_a_mapping_key(raw):
    mapping = stage_mapping_interpretation(
        {"1": "one", "True": "true"}, default="fallback"
    )
    result = mapping.decode(raw)
    assert not result.available
    assert result.value is None
    assert result.diagnostic == "invalid_raw_type"


def test_mapping_is_detached_and_immutable_after_staging():
    source = {"on": [1, 2]}
    mapping = stage_mapping_interpretation(source)
    source["on"].append(3)
    result = mapping.decode("on")
    assert result.value.value == (1, 2)
    with pytest.raises(TypeError):
        mapping.mapping["new"] = mapping.mapping["on"]
    with pytest.raises(TypeError):
        result.value.value[0] = 4


def test_invalid_static_value_or_foreign_sentinel_rejects_at_staging():
    with pytest.raises(PayloadValidationError):
        stage_mapping_interpretation({"bad": float("nan")})
    with pytest.raises(PayloadValidationError):
        stage_mapping_interpretation({}, default=float("inf"))
    with pytest.raises(TypeError, match="singleton"):
        stage_mapping_interpretation({}, default=NoDefault())
    with pytest.raises(TypeError, match="primitive string"):
        stage_mapping_interpretation({1: True})
    with pytest.raises(TypeError, match="dictionary"):
        stage_mapping_interpretation([("on", True)])
    with pytest.raises(TypeError, match="Stage"):
        MappingInterpretation()


def test_static_value_payload_boundary_is_checked_before_runtime():
    allowed = MAX_PAYLOAD_BYTES - 2
    stage_mapping_interpretation({"on": "x" * (allowed - 1)})
    stage_mapping_interpretation({"on": "x" * allowed})
    with pytest.raises(PayloadValidationError):
        stage_mapping_interpretation({"on": "x" * (allowed + 1)})


def test_mapping_can_drive_the_ha_binding_reader_availability_port():
    mapping = stage_mapping_interpretation({"on": True})

    class States:
        def get(self, entity_id):
            assert entity_id == "binary_sensor.one"
            return type("State", (), {"state": "other", "attributes": {}})()

    reader = HABindingReader(States(), lambda _, raw: mapping.decode(raw).available)
    assert (
        reader.read_sensor(
            StagedSensorRead("one", StateReadBinding("binary_sensor.one"))
        )
        is False
    )


@settings(max_examples=30, deadline=None)
@given(
    st.dictionaries(
        st.text(alphabet="abc", min_size=1, max_size=5), st.booleans(), max_size=12
    )
)
def test_property_every_staged_key_keeps_its_value_and_unmapped_is_unavailable(values):
    mapping = stage_mapping_interpretation(values)
    for key, expected in values.items():
        result = mapping.decode(key)
        assert result.available and result.value.value is expected
    absent = mapping.decode("outside-vocabulary")
    assert not absent.available and absent.value is None
