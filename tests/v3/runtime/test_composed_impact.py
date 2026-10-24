"""Impact confirmation is bound to the exact base and candidate fingerprints."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.generations import LayerGenerationRef
from custom_components.heima.v3.runtime.composed_impact import (
    ComposedImpactEntry,
    stage_composed_impact,
    validate_composed_impact_confirmation,
)


def _refs():
    return tuple(
        LayerGenerationRef(f"layer{number}", f"g{number}", f"fingerprint-{number}")
        for number in range(2, 7)
    )


def test_impact_preview_binds_base_candidate_and_ordered_causes():
    refs = _refs()
    breaking = ComposedImpactEntry("layer5", "reaction.a", "breaking", "missing sensor")
    semantic = ComposedImpactEntry("layer3", "learner.a", "semantic_only", "sensor changed")
    preview = stage_composed_impact("base", refs, (breaking, semantic))
    assert preview.entries == (semantic, breaking)
    assert preview.requires_confirmation
    assert (
        preview.fingerprint == stage_composed_impact("base", refs, (semantic, breaking)).fingerprint
    )
    assert (
        preview.fingerprint
        != stage_composed_impact("other", refs, (breaking, semantic)).fingerprint
    )
    changed = (replace(refs[0], definition_fingerprint="changed"), *refs[1:])
    assert (
        preview.fingerprint
        != stage_composed_impact("base", changed, (breaking, semantic)).fingerprint
    )
    assert (
        preview.fingerprint
        != stage_composed_impact(
            "base", refs, (replace(breaking, cause="different"), semantic)
        ).fingerprint
    )


def test_empty_impact_needs_no_confirmation_but_still_binds_candidate():
    preview = stage_composed_impact(None, _refs(), ())
    assert not preview.requires_confirmation
    assert len(preview.fingerprint) == 64
    assert preview.fingerprint != stage_composed_impact("base", _refs(), ()).fingerprint


def test_confirmation_requires_current_base_and_exact_reviewed_fingerprint():
    entry = ComposedImpactEntry("layer5", "reaction.a", "breaking", "source gone")
    impact = stage_composed_impact("base", _refs(), (entry,))
    validate_composed_impact_confirmation("base", impact, impact.fingerprint)
    for active, reviewed, expected in (
        ("newer", impact.fingerprint, "no longer active"),
        ("base", None, "requires administrator confirmation"),
        ("base", "stale", "differs from current preview"),
    ):
        with pytest.raises(ValueError, match=expected):
            validate_composed_impact_confirmation(active, impact, reviewed)
    with pytest.raises(ValueError, match="canonical preview"):
        validate_composed_impact_confirmation(
            "base", replace(impact, fingerprint="fabricated"), "fabricated"
        )


def test_empty_impact_accepts_no_confirmation_but_rejects_stale_base_or_supplied_digest():
    impact = stage_composed_impact(None, _refs(), ())
    validate_composed_impact_confirmation(None, impact, None)
    validate_composed_impact_confirmation(None, impact, impact.fingerprint)
    with pytest.raises(ValueError, match="no longer active"):
        validate_composed_impact_confirmation("committed", impact, None)
    with pytest.raises(ValueError, match="differs from current preview"):
        validate_composed_impact_confirmation(None, impact, "stale")


def test_malformed_and_duplicate_impact_inputs_reject():
    refs = _refs()
    entry = ComposedImpactEntry("layer7", "extension.a", "semantic_only", "input changed")
    with pytest.raises(ValueError, match="repeats"):
        stage_composed_impact("base", refs, (entry, entry))
    with pytest.raises(ValueError, match="five canonical"):
        stage_composed_impact("base", refs[::-1], (entry,))
    with pytest.raises(ValueError, match="base"):
        stage_composed_impact("", refs, ())
    with pytest.raises(TypeError, match="concrete"):
        stage_composed_impact("base", refs, (object(),))
    with pytest.raises(ValueError, match="unknown layer"):
        ComposedImpactEntry("layer8", "panel", "breaking", "source gone")
    with pytest.raises(ValueError, match="unknown classification"):
        ComposedImpactEntry("layer3", "learner", "unaffected", "source gone")


@given(
    st.lists(st.text(alphabet="abc", min_size=1, max_size=5), min_size=0, max_size=7, unique=True)
)
@settings(max_examples=20)
def test_property_entry_permutation_preserves_fingerprint(causes):
    entries = tuple(
        ComposedImpactEntry("layer3", f"consumer-{number}", "semantic_only", cause)
        for number, cause in enumerate(causes)
    )
    first = stage_composed_impact("base", _refs(), entries)
    reversed_preview = stage_composed_impact("base", _refs(), entries[::-1])
    assert first.fingerprint == reversed_preview.fingerprint
    assert first.requires_confirmation is bool(causes)
