"""Layer-0 §7.4 immutable cycle view and recovery target shape."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_view import (
    FrozenRecoveryView,
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
    freeze_recovery_view,
)
from custom_components.heima.v3.runtime.recovery_episode import RecoveryCycleClassification

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def target(*, facet: str = "on", value: str = "true") -> RecoveryTargetSnapshot:
    return RecoveryTargetSnapshot(
        "light.a",
        "main",
        "light.kitchen",
        "light.state.v1",
        (RecoveryFacetBaseline(facet, value, WHEN, "direct", None, None, "admin_command"),),
        "reconcile",
        "fingerprint-a",
    )


def test_normal_episode_exposes_copied_baseline_with_stable_fingerprint():
    original = target()
    ready = RecoveryCycleClassification("normal", "episode-a", True)
    view = freeze_recovery_view(ready, (original,))
    assert view.state == "normal"
    assert view.recovery_episode_id == "episode-a"
    assert view.baselines == (original,)
    assert len(view.fingerprint) == 64
    assert freeze_recovery_view(ready, (original,)).fingerprint == view.fingerprint
    assert freeze_recovery_view(ready, (target(value="false"),)).fingerprint != view.fingerprint


@pytest.mark.parametrize(
    "state", ["startup_recovery", "power_recovery", "degraded_recovery", "recovery_settling"]
)
def test_non_normal_state_exposes_explicit_empty_baselines(state):
    decision = RecoveryCycleClassification(state, "episode-a", False)
    view = freeze_recovery_view(decision, (target(),))
    assert view.baselines == ()
    assert view.recovery_episode_id == "episode-a"


def test_plain_restart_never_exposes_baselines():
    decision = RecoveryCycleClassification("normal", None, False)
    assert freeze_recovery_view(decision, (target(),)).baselines == ()


def test_facet_authority_and_canonical_json_value_are_strict():
    with pytest.raises(ValueError, match="canonical"):
        target(value='{"b":2, "a":1}')
    with pytest.raises(ValueError, match="anchor"):
        RecoveryFacetBaseline("on", "true", WHEN, "reaction", None, None, None)
    with pytest.raises(ValueError, match="anchor"):
        RecoveryFacetBaseline("on", "true", WHEN, "direct", "reaction-a", None, "admin_command")
    reaction = RecoveryFacetBaseline(
        "on", "true", WHEN, "reaction", "reaction-a", "generation-a", None
    )
    assert reaction.reaction_id == "reaction-a"
    with pytest.raises(ValueError, match="anchor"):
        RecoveryFacetBaseline(
            "on", "true", WHEN, "reaction", "reaction-a", "generation-a", "admin_command"
        )


def test_facet_and_channel_order_are_canonical_and_unique():
    first = target(facet="brightness", value="0.5")
    second = target()
    with pytest.raises(ValueError, match="order"):
        RecoveryTargetSnapshot(
            "light.a",
            "main",
            "light.kitchen",
            "light.state.v1",
            second.facets + first.facets,
            "reconcile",
            "fingerprint-a",
        )
    with pytest.raises(ValueError, match="order"):
        freeze_recovery_view(
            RecoveryCycleClassification("normal", "episode-a", True),
            (second, second),
        )


def test_direct_frozen_view_rejects_a_changed_fingerprint():
    view = freeze_recovery_view(
        RecoveryCycleClassification("normal", "episode-a", True), (target(),)
    )
    with pytest.raises(ValueError, match="fingerprint"):
        FrozenRecoveryView(view.state, view.recovery_episode_id, view.baselines, "wrong")


@settings(max_examples=40)
@given(st.booleans())
def test_changing_a_canonical_target_value_changes_view_identity(value):
    ready = RecoveryCycleClassification("normal", "episode-a", True)
    candidate = target(value="true" if value else "false")
    view = freeze_recovery_view(ready, (candidate,))
    assert (
        view.fingerprint
        != freeze_recovery_view(ready, (target(value="false" if value else "true"),)).fingerprint
    )
    FrozenRecoveryView.__post_init__(view)
