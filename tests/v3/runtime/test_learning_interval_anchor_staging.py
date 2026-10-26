"""Layer-3 slow-path interval anchor staging."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.learning_interval_anchor_staging import (
    IntervalAnchor,
    StagedIntervalAnchor,
    stage_interval_anchor,
)


def test_five_minute_boundary_and_long_interval_stage():
    for seconds in (300, 86_400):
        declaration = IntervalAnchor(Window(seconds))
        staged = stage_interval_anchor(declaration)
        assert staged.declaration is declaration
        assert staged.sampling_interval.seconds == seconds


@pytest.mark.parametrize("seconds", (0.001, 299.999))
def test_interval_below_five_minutes_rejects(seconds):
    with pytest.raises(ValueError, match="five minutes"):
        stage_interval_anchor(IntervalAnchor(Window(seconds)))


@pytest.mark.parametrize("invalid", (None, 300, True, "300", object()))
def test_interval_requires_window(invalid):
    with pytest.raises(TypeError, match="Window"):
        stage_interval_anchor(IntervalAnchor(invalid))


def test_mutated_window_and_direct_result_reject():
    window = Window(300)
    object.__setattr__(window, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        stage_interval_anchor(IntervalAnchor(window))
    with pytest.raises(TypeError, match="Stage an interval anchor"):
        StagedIntervalAnchor(IntervalAnchor(Window(300)), Window(300))


@settings(max_examples=30)
@given(st.floats(min_value=300, max_value=1_000_000, allow_nan=False, allow_infinity=False))
def test_property_valid_interval_preserved(seconds):
    staged = stage_interval_anchor(IntervalAnchor(Window(seconds)))
    assert staged.sampling_interval.seconds == seconds
