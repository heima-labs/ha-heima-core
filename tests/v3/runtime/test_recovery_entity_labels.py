"""§7.2 labels never turn a difference into proof of an offline action."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.recovery_entity_labels import (
    classify_recovery_difference,
)


@pytest.mark.parametrize(
    ("different", "reset_match", "expected"),
    [
        (False, False, None),
        (False, True, None),
        (True, False, "unknown_during_downtime"),
        (True, True, "power_restore_candidate"),
    ],
)
def test_recovery_difference_label_table(different, reset_match, expected):
    assert (
        classify_recovery_difference(
            differed_from_checkpoint=different, matches_known_power_on_behavior=reset_match
        )
        == expected
    )


@settings(max_examples=30)
@given(st.booleans(), st.booleans())
def test_candidate_label_always_requires_both_difference_and_known_match(different, reset_match):
    label = classify_recovery_difference(
        differed_from_checkpoint=different, matches_known_power_on_behavior=reset_match
    )
    if label == "power_restore_candidate":
        assert different and reset_match
    if not different:
        assert label is None


def test_nonboolean_evidence_is_rejected():
    with pytest.raises(TypeError, match="boolean"):
        classify_recovery_difference(
            differed_from_checkpoint=1, matches_known_power_on_behavior=False
        )
