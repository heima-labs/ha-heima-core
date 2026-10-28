"""Cross-declaration checks for a Layer-3 SampleBinding shape."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.learning_sample_binding_shape import (
    NoOutcome,
    StagedSampleBindingShape,
)
from tests.v3.support.learning_sample_binding_shape import assemble as _assemble
from tests.v3.support.learning_sample_binding_shape import pieces as _pieces


def test_interval_allows_anchor_instant_point_and_empty_features():
    shape = _assemble(features=())
    assert shape.features == ()
    assert shape.outcome.declaration.horizon is None


@pytest.mark.parametrize("anchor_index", (5, 6))
def test_transition_or_event_anchor_requires_future_point(anchor_index):
    pieces = _pieces()
    with pytest.raises(ValueError, match="positive PointOutcome horizon"):
        _assemble(anchor=pieces[anchor_index], outcome=pieces[2])
    assert _assemble(anchor=pieces[anchor_index], outcome=pieces[3]).outcome is pieces[3]


def test_duplicate_name_across_feature_kinds_rejected():
    asof, sequence, *_ = _pieces()
    with pytest.raises(ValueError, match="duplicate feature name"):
        _assemble(features=(asof, sequence))


def test_structural_no_outcome_does_not_claim_family_admission():
    assert type(_assemble(outcome=NoOutcome()).outcome) is NoOutcome


@pytest.mark.parametrize(
    "changes,exception",
    [
        ({"binding_id": ""}, ValueError),
        ({"version": 0}, ValueError),
        ({"usage": "other"}, ValueError),
        ({"features": (object(),)}, TypeError),
        ({"anchor": object()}, TypeError),
        ({"outcome": object()}, TypeError),
    ],
)
def test_invalid_shape_rejected(changes, exception):
    with pytest.raises(exception):
        _assemble(**changes)


def test_staged_shape_constructor_is_sealed():
    shape = _assemble()
    with pytest.raises(TypeError, match="Assemble"):
        StagedSampleBindingShape(
            shape.binding_id,
            shape.version,
            shape.anchor,
            shape.features,
            shape.outcome,
            shape.usage,
        )


@settings(max_examples=25, derandomize=True)
@given(st.integers(min_value=1, max_value=2**20))
def test_positive_versions_are_preserved(version):
    assert _assemble(version=version).version == version
