"""Preserve every resolved Layer-3 sample source use separately."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.learning_sample_binding_shape import (
    NoOutcome,
    assemble_sample_binding_shape,
)
from custom_components.heima.v3.runtime.learning_sample_source_uses import sample_source_uses
from tests.v3.runtime.test_learning_sample_binding_shape import _pieces


def _shape(*, anchor_index=4, feature_indices=(0,), outcome_index=3, no_outcome=False):
    pieces = _pieces()
    return assemble_sample_binding_shape(
        binding_id="learner-input",
        version=1,
        anchor=pieces[anchor_index],
        features=tuple(pieces[index] for index in feature_indices),
        outcome=NoOutcome() if no_outcome else pieces[outcome_index],
        usage="analysis_only",
    )


@pytest.mark.parametrize(
    "anchor_index,feature_indices,no_outcome,expected",
    [
        (4, (), True, ()),
        (4, (0,), False, (("feature", "value"), ("outcome", "outcome"))),
        (5, (), False, (("anchor", "anchor"), ("outcome", "outcome"))),
        (6, (1,), False, (("anchor", "anchor"), ("feature", "value"), ("outcome", "outcome"))),
    ],
)
def test_source_use_roles_are_distinct(anchor_index, feature_indices, no_outcome, expected):
    uses = sample_source_uses(
        _shape(anchor_index=anchor_index, feature_indices=feature_indices, no_outcome=no_outcome)
    )
    assert tuple((use.kind, use.use_id) for use in uses) == expected
    assert all(use.binding_id == "learner-input" for use in uses)
    assert all(use.source.owner_id in ("state_owner", "event_owner") for use in uses)
    assert all(
        use.source.emission_kind == ("state" if use.source.owner_id == "state_owner" else "event")
        for use in uses
    )


def test_feature_and_outcome_can_use_same_source_without_collapsing():
    uses = sample_source_uses(_shape())
    assert len(uses) == 2
    assert uses[0].source == uses[1].source
    assert uses[0].kind != uses[1].kind


@settings(max_examples=8)
@given(st.booleans())
def test_property_anchor_source_present_exactly_when_anchor_has_one(event_anchor):
    uses = sample_source_uses(_shape(anchor_index=6 if event_anchor else 4))
    assert sum(use.kind == "anchor" for use in uses) == int(event_anchor)


def test_unstaged_input_rejects():
    with pytest.raises(TypeError, match="staged binding shape"):
        sample_source_uses(object())
