"""Canonical consumer IDs keep Reaction and guard-profile scopes distinct."""

from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.layer5_invalidations import layer5_invalidations


def test_mixed_layer_ids_keep_only_typed_layer5_consumers():
    result = layer5_invalidations(
        ("layer5:r", "layer5:guard_profile:g", "layer4:r", "layer5:guard_profile:g2")
    )
    assert result.reactions == frozenset({"r"})
    assert result.guard_profiles == frozenset({"g", "g2"})


@given(st.sets(st.sampled_from(("r", "s", "t"))))
def test_reaction_ids_are_not_reclassified_as_profiles(ids):
    result = layer5_invalidations(tuple("layer5:" + item for item in ids))
    assert result.reactions == ids
    assert result.guard_profiles == frozenset()
