"""Layer-2 quantitative interpretation with explicit core units."""

from math import inf, nan, pi

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    Bucket,
    BucketReadResult,
    NumericInterpretation,
    NumericReadResult,
    RegisteredUnitConversion,
    UnitConversionRef,
    build_core_unit_conversion_registry,
    parse_strict_number,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)


def _registry():
    return build_core_unit_conversion_registry(
        frozenset({"deg", "rad", "°C"}),
        (
            RegisteredUnitConversion(
                UnitConversionRef("angle.degrees_to_radians.v1", "1"),
                "deg",
                "rad",
                lambda value: value * pi / 180,
            ),
        ),
    )


def _unit(source="°C", canonical="°C", conversion=None):
    return stage_quantitative_unit_contract(
        source_unit=source,
        canonical_unit=canonical,
        source_unit_authority="ha_state_metadata",
        conversion_ref=conversion,
        registry=_registry(),
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0, 0.0),
        (1.5, 1.5),
        ("12.5", 12.5),
        (".5", 0.5),
        ("1e-3", 0.001),
        ("-2.", -2.0),
        ("+3E+2", 300.0),
    ],
)
def test_strict_parser_accepts_only_full_ascii_decimal_or_finite_numbers(raw, expected):
    assert parse_strict_number(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        True,
        False,
        " 1",
        "1 ",
        "1,5",
        "1_000",
        "NaN",
        "inf",
        "∞",
        "１２",
        "1e",
        "",
        nan,
        inf,
        -inf,
        object(),
        10**400,
    ],
)
def test_invalid_raw_number_is_unavailable_with_diagnostic(raw):
    assert parse_strict_number(raw) is None
    assert NumericInterpretation().decode(raw, _unit()) == NumericReadResult(
        False, None, "invalid_numeric_input"
    )


def test_registered_conversion_is_exact_and_runs_before_numeric_and_bucket_output():
    ref = UnitConversionRef("angle.degrees_to_radians.v1", "1")
    unit = _unit("deg", "rad", ref)
    assert NumericInterpretation().decode("180", unit) == NumericReadResult(True, pi, None)
    buckets = stage_bucket_interpretation((Bucket("low", pi / 2), Bucket("high", None)))
    assert buckets.decode("90", unit) == BucketReadResult(True, "low", None)
    assert buckets.decode("91", unit) == BucketReadResult(True, "high", None)


def test_staged_unit_contract_equality_uses_declared_conversion_reference():
    ref = UnitConversionRef("angle.degrees_to_radians.v1", "1")

    def stage(registry, *, source="deg", canonical="rad", conversion=ref):
        return stage_quantitative_unit_contract(
            source_unit=source,
            canonical_unit=canonical,
            source_unit_authority="ha_state_metadata",
            conversion_ref=conversion,
            registry=registry,
        )

    first = stage(build_initial_core_unit_registry())
    second = stage(build_initial_core_unit_registry())
    assert first._convert is not second._convert
    assert first == second
    assert first.normalize("180") == (pi, None)
    assert second.normalize("180") == (pi, None)

    other_ref = UnitConversionRef("angle.degrees_to_radians.v2", "2")
    other_registry = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}),
        (RegisteredUnitConversion(other_ref, "deg", "rad", lambda value: value * pi / 180),),
    )
    assert first != stage(other_registry, conversion=other_ref)
    assert first != stage(
        build_initial_core_unit_registry(), source="rad", canonical="rad", conversion=None
    )


@pytest.mark.parametrize(
    ("source", "canonical", "conversion", "message"),
    [
        ("°F", "°C", None, "unknown core unit"),
        ("deg", "rad", None, "registered conversion"),
        ("deg", "rad", UnitConversionRef("wrong", "1"), "exact unit pair"),
        ("rad", "deg", UnitConversionRef("angle.degrees_to_radians.v1", "1"), "exact unit pair"),
        ("°C", "°C", UnitConversionRef("angle.degrees_to_radians.v1", "1"), "must not"),
    ],
)
def test_unit_contract_rejects_unknown_or_implicit_conversion(
    source, canonical, conversion, message
):
    with pytest.raises(ValueError, match=message):
        _unit(source, canonical, conversion)


def test_unit_registry_rejects_duplicate_reference_and_unknown_unit():
    conversion = RegisteredUnitConversion(UnitConversionRef("x", "1"), "deg", "rad", lambda x: x)
    with pytest.raises(ValueError, match="Duplicate"):
        build_core_unit_conversion_registry(frozenset({"deg", "rad"}), (conversion, conversion))
    with pytest.raises(ValueError, match="unknown core unit"):
        build_core_unit_conversion_registry(frozenset({"deg"}), (conversion,))


@pytest.mark.parametrize(
    ("buckets", "message"),
    [
        ((), "nonempty"),
        ((Bucket("a", 1.0),), "open-ended top"),
        ((Bucket("a", None), Bucket("b", 2.0)), "must be last"),
        ((Bucket("a", 2.0), Bucket("b", 2.0), Bucket("c", None)), "strictly increase"),
        ((Bucket("a", 2.0), Bucket("b", 1.0), Bucket("c", None)), "strictly increase"),
    ],
)
def test_bucket_staging_requires_total_strictly_ordered_intervals(buckets, message):
    with pytest.raises(ValueError, match=message):
        stage_bucket_interpretation(buckets)


def test_bucket_threshold_is_inclusive_and_open_top_covers_negative_and_positive_values():
    buckets = stage_bucket_interpretation((Bucket("below", 0), Bucket("above", None)))
    unit = _unit()
    assert buckets.decode(-0.01, unit) == BucketReadResult(True, "below", None)
    assert buckets.decode(0, unit) == BucketReadResult(True, "below", None)
    assert buckets.decode(0.01, unit) == BucketReadResult(True, "above", None)
    assert stage_bucket_interpretation((Bucket("only", None),)).decode(1e100, unit) == (
        BucketReadResult(True, "only", None)
    )


def test_invalid_converted_number_is_unavailable_without_selecting_bucket():
    registry = build_core_unit_conversion_registry(
        frozenset({"a", "b"}),
        (RegisteredUnitConversion(UnitConversionRef("bad", "1"), "a", "b", lambda _: inf),),
    )
    unit = stage_quantitative_unit_contract(
        source_unit="a",
        canonical_unit="b",
        source_unit_authority="ha_state_metadata",
        conversion_ref=UnitConversionRef("bad", "1"),
        registry=registry,
    )
    assert NumericInterpretation().decode("1", unit) == NumericReadResult(
        False, None, "invalid_converted_number"
    )
    assert stage_bucket_interpretation((Bucket("any", None),)).decode("1", unit) == (
        BucketReadResult(False, None, "invalid_converted_number")
    )


def test_converter_boolean_or_arithmetic_failure_cannot_publish_a_number():
    def fails(_value):
        raise ArithmeticError("bad core conversion")

    for converter in (lambda _: True, fails):
        registry = build_core_unit_conversion_registry(
            frozenset({"a", "b"}),
            (RegisteredUnitConversion(UnitConversionRef("bad", "1"), "a", "b", converter),),
        )
        unit = stage_quantitative_unit_contract(
            source_unit="a",
            canonical_unit="b",
            source_unit_authority="ha_state_metadata",
            conversion_ref=UnitConversionRef("bad", "1"),
            registry=registry,
        )
        assert NumericInterpretation().decode(1, unit) == NumericReadResult(
            False, None, "invalid_converted_number"
        )


@given(value=st.floats(allow_nan=False, allow_infinity=False, width=32))
@settings(max_examples=50)
def test_property_finite_identity_values_are_total_and_bucket_partition_is_exact(value):
    unit = _unit()
    reading = NumericInterpretation().decode(value, unit)
    assert reading == NumericReadResult(True, float(value), None)
    buckets = stage_bucket_interpretation((Bucket("negative", 0), Bucket("positive", None)))
    expected = "negative" if value <= 0 else "positive"
    assert buckets.decode(value, unit) == BucketReadResult(True, expected, None)
