"""A4 coalesced per-channel recovery target baselines."""

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.runtime.recovery_targets import RecoveryTargets

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def target(
    facet: str,
    value: str,
    *,
    channel: str = "main",
    fingerprint: str = "fp-a",
    policy: str = "reconcile",
) -> RecoveryTargetSnapshot:
    return RecoveryTargetSnapshot(
        "light.a",
        channel,
        "light.kitchen",
        "light.state.v1",
        (RecoveryFacetBaseline(facet, value, WHEN, "direct", None, None, "admin_command"),),
        policy,
        fingerprint,
    )


def test_updates_replace_only_touched_facets_and_coalesce_per_channel():
    owner = RecoveryTargets()
    assert owner.accept_update(target("on", "true")) == "updated"
    assert owner.accept_update(target("brightness", "0.5")) == "updated"
    assert owner.accept_update(target("on", "false")) == "updated"
    merged = owner.snapshot()[0]
    assert [facet.facet for facet in merged.facets] == ["brightness", "on"]
    assert [facet.value for facet in merged.facets] == ["0.5", "false"]
    assert owner.accept_update(target("on", "false")) == "unchanged"
    assert len(owner.snapshot()) == 1


def test_changed_semantics_discards_untouched_old_facets():
    owner = RecoveryTargets()
    owner.accept_update(target("on", "true"))
    owner.accept_update(target("brightness", "0.5", fingerprint="fp-b"))
    assert [facet.facet for facet in owner.snapshot()[0].facets] == ["brightness"]


def test_oversized_update_omits_whole_channel_without_erasing_other_channels():
    owner = RecoveryTargets()
    owner.accept_update(target("on", "true"))
    owner.accept_update(target("on", "true", channel="accent"))
    huge = target("brightness", json.dumps("x" * 8192))
    assert owner.accept_update(huge) == "omitted"
    assert [(item.controlled_channel, item.facets[0].facet) for item in owner.snapshot()] == [
        ("accent", "on")
    ]


def test_generation_cutover_keeps_only_matching_endpoint_policy_and_fingerprint():
    owner = RecoveryTargets()
    owner.accept_update(target("on", "true"))
    owner.accept_update(target("on", "true", channel="accent"))
    owner.retain_compatible({("light.a", "main"): ("fp-a", "reconcile")})
    assert [(item.actuator_id, item.controlled_channel) for item in owner.snapshot()] == [
        ("light.a", "main")
    ]
    owner.retain_compatible({("light.a", "main"): ("fp-b", "reconcile")})
    assert owner.snapshot() == ()


@settings(max_examples=40)
@given(st.booleans(), st.booleans())
def test_independent_facet_update_order_has_same_final_snapshot(first: bool, second: bool):
    a = target("on", "true" if first else "false")
    b = target("brightness", "0.5" if second else "0.25")
    left = RecoveryTargets()
    right = RecoveryTargets()
    left.accept_update(a)
    left.accept_update(b)
    right.accept_update(b)
    right.accept_update(a)
    assert left.snapshot() == right.snapshot()


def test_non_target_rejected():
    with pytest.raises(TypeError, match="typed"):
        RecoveryTargets().accept_update({"facet": "on"})
