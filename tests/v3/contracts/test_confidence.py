"""One Layer-1 owner validates all standardized confidence functions."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.confidence import (
    categorical_confidence,
    combined_confidence,
    continuous_confidence,
)


def test_categorical_ratio_and_invalid_population():
    assert categorical_confidence(0, 4) == 0
    assert categorical_confidence(3, 4) == 0.75
    assert categorical_confidence(4, 4) == 1
    for support, total in ((1, 0), (5, 4), (-1, 4), (True, 4), (1, float("nan")), (1, 10**10000)):
        with pytest.raises(ValueError, match="categorical"):
            categorical_confidence(support, total)


def test_continuous_inverse_dispersion_and_floor():
    assert continuous_confidence(0, 10, 0.2) == 1
    assert continuous_confidence(3, 10, 0.2) == 0.7
    assert continuous_confidence(100, 10, 0.2) == 0.2
    for dispersion, scale, floor in (
        (-1, 1, 0),
        (0, 0, 0),
        (0, 1, 1.1),
        (True, 1, 0),
        (0, float("inf"), 0),
        (0, 1, float("nan")),
    ):
        with pytest.raises(ValueError, match="continuous"):
            continuous_confidence(dispersion, scale, floor)


def test_combined_min_max_singleton_and_rejections():
    assert combined_confidence((0.2, 0.8), "min") == 0.2
    assert combined_confidence((0.2, 0.8), "max") == 0.8
    assert combined_confidence((0.4,), "max") == 0.4
    for values, mode in (
        ((), "min"),
        ((True,), "min"),
        ((-0.1,), "max"),
        ((float("inf"),), "max"),
        ((0.3,), "mean"),
    ):
        with pytest.raises(ValueError, match="combined"):
            combined_confidence(values, mode)


@settings(max_examples=40)
@given(
    st.floats(min_value=0, max_value=1, allow_nan=False),
    st.floats(min_value=0, max_value=1, allow_nan=False),
)
def test_property_combined_confidence_is_bounded_by_inputs(a, b):
    assert combined_confidence((a, b), "min") <= a <= combined_confidence((a, b), "max")
    assert combined_confidence((a, b), "min") <= b <= combined_confidence((a, b), "max")
