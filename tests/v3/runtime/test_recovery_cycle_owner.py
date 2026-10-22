"""A4 composition of frozen-set intake, first reads and CA4-152 precedence."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.payloads import freeze_persisted_projection
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.runtime.recovery_cycle_owner import RecoveryCycleOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    StoredCriticalCheckpointEntries,
)

START = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def at(seconds: int) -> EvidenceInstant:
    return format_instant(datetime(2026, 10, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds))


def setup(
    count: int, *, power_sensor: bool = False, baselines: int | None = None
) -> tuple[RecoveryCycleOwner, tuple[RecoveryObservationMember, ...]]:
    sensors = tuple(RecoveryObservationMember(f"s.{index}", "sensor") for index in range(count))
    power = (RecoveryObservationMember("mains", "power_evidence"),) if power_sensor else ()
    observation_set = build_recovery_observation_set("generation-a", sensors + power)
    baseline_count = count if baselines is None else baselines
    stored = StoredCriticalCheckpointEntries(
        START,
        observation_set.generation_id,
        observation_set.fingerprint,
        tuple(
            (member, freeze_persisted_projection({"state": "off"}))
            for member in sensors[:baseline_count]
        ),
    )
    return RecoveryCycleOwner(observation_set, stored, START, run_id="run-a"), sensors + power


def read(
    owner: RecoveryCycleOwner,
    member: RecoveryObservationMember,
    second: int,
    *,
    available: bool = True,
    state: str = "off",
    power_transition: bool = False,
) -> None:
    owner.read_fresh(
        member,
        available,
        {"state": state} if available else None,
        at(second),
        power_off_to_on_during_downtime=power_transition,
    )


def test_pattern_is_assessed_at_startup_completion_from_baselined_members():
    owner, members = setup(4, baselines=2)
    read(owner, members[0], 1, state="on")
    assert owner.classify(at(1)).state == "startup_recovery"
    for member in members[1:]:
        read(owner, member, 2)
    decision = owner.classify(at(2))
    assert decision.state == "power_recovery"
    assert decision.recovery_episode_id
    assert owner.classify(at(3)).state == "recovery_settling"


def test_silent_baselined_member_counts_at_60_seconds_then_first_read_can_clear():
    owner, members = setup(4, baselines=2)
    for member in members[1:]:
        read(owner, member, 1)
    assert owner.classify(at(59)).state == "startup_recovery"
    at_timeout = owner.classify(at(60))
    assert at_timeout.state == "power_recovery"
    read(owner, members[0], 61)
    assert owner.classify(at(61)).recovery_episode_id == at_timeout.recovery_episode_id


def test_declared_power_sensor_disables_pattern_and_mints_during_startup():
    owner, members = setup(4, power_sensor=True)
    for member in members[:4]:
        read(owner, member, 1, state="on")
    assert owner.classify(at(1)).state == "startup_recovery"
    read(owner, members[4], 2, power_transition=True)
    decision = owner.classify(at(2))
    assert decision.state == "power_recovery"
    assert decision.recovery_episode_id


def test_declared_power_sensor_without_transition_never_uses_pattern():
    owner, members = setup(4, power_sensor=True)
    for member in members:
        read(owner, member, 1, state="on")
    assert owner.classify(at(1)).state == "recovery_settling"
    assert owner.classify(at(121)).recovery_episode_id is None


def test_power_transition_is_not_replayed_after_completed_episode():
    owner, members = setup(1, power_sensor=True)
    read(owner, members[0], 1)
    read(owner, members[1], 1, power_transition=True)
    first = owner.classify(at(1))
    assert owner.classify(at(2)).state == "recovery_settling"
    normal = owner.classify(at(122))
    assert normal.reconciliation_ready
    assert owner.complete_reconciliation(first.recovery_episode_id)
    assert owner.classify(at(123)).recovery_episode_id is None


def test_foreign_transition_cannot_mint_an_episode():
    owner, members = setup(1)
    with pytest.raises(ValueError, match="power-evidence member"):
        read(owner, members[0], 1, power_transition=True)
    assert owner.classify(at(1)).state == "startup_recovery"


def test_generation_cutover_replaces_members_and_drops_old_transition():
    owner, old_members = setup(2, power_sensor=True)
    read(owner, old_members[2], 1, power_transition=True)
    replacement = build_recovery_observation_set(
        "generation-b", (RecoveryObservationMember("new", "sensor"),)
    )
    owner.replace_observation_set(replacement, None)
    assert owner.observation_set is replacement
    assert owner.classify(at(2)).recovery_episode_id is None
    with pytest.raises(ValueError, match="outside"):
        read(owner, old_members[0], 3)
    read(owner, replacement.members[0], 3)
    assert owner.classify(at(3)).state == "recovery_settling"


def test_generation_cutover_preserves_an_existing_episode():
    owner, members = setup(1, power_sensor=True)
    read(owner, members[0], 1)
    read(owner, members[1], 1, power_transition=True)
    first = owner.classify(at(1))
    replacement = build_recovery_observation_set(
        "generation-b", (RecoveryObservationMember("new", "sensor"),)
    )
    owner.replace_observation_set(replacement, None)
    read(owner, replacement.members[0], 2)
    later = owner.classify(at(2))
    assert later.recovery_episode_id == first.recovery_episode_id
    assert later.state == "recovery_settling"


def test_rejected_backward_read_keeps_first_read_baseline_pending():
    owner, members = setup(1)
    assert owner.classify(at(1)).state == "startup_recovery"
    with pytest.raises(ValueError, match="previous cycle"):
        read(owner, members[0], 0, state="on")
    read(owner, members[0], 2, state="off")
    assert owner.classify(at(2)).recovery_episode_id is None


def test_cycle_barrier_freezes_view_before_later_intake():
    owner, members = setup(1, power_sensor=True)
    read(owner, members[0], 1)
    read(owner, members[1], 1, power_transition=True)
    first = owner.capture_at_barrier(CycleInputBarrier(1, at(1), 0), ())
    assert first.state == "power_recovery"
    read(owner, members[0], 2, available=False)
    second = owner.capture_at_barrier(CycleInputBarrier(2, at(2), 0), ())
    assert second.state == "recovery_settling"
    assert second.fingerprint != first.fingerprint
    assert first.state == "power_recovery"


def test_barrier_exposes_only_eligible_baselines_after_normal():
    owner, members = setup(1, power_sensor=True)
    read(owner, members[0], 1)
    read(owner, members[1], 1, power_transition=True)
    facet = RecoveryFacetBaseline("on", "true", at(1), "direct", None, None, "admin_command")
    target = RecoveryTargetSnapshot(
        "light.a", "main", "light.kitchen", "light.state.v1", (facet,), "reconcile", "fp-a"
    )
    first = owner.capture_at_barrier(CycleInputBarrier(1, at(1), 0), (target,))
    assert first.baselines == ()
    owner.capture_at_barrier(CycleInputBarrier(2, at(2), 0), (target,))
    normal = owner.capture_at_barrier(CycleInputBarrier(3, at(122), 0), (target,))
    assert normal.state == "normal"
    assert normal.baselines == (target,)


def test_barrier_reads_durable_baselines_only_for_reconciliation_cycle():
    owner, members = setup(1, power_sensor=True)
    read(owner, members[0], 1)
    read(owner, members[1], 1, power_transition=True)
    calls = []

    def eligible():
        calls.append("read")
        return ()

    assert (
        owner.capture_at_barrier(CycleInputBarrier(1, at(1), 0), eligible).state == "power_recovery"
    )
    assert (
        owner.capture_at_barrier(CycleInputBarrier(2, at(2), 0), eligible).state
        == "recovery_settling"
    )
    assert calls == []
    normal = owner.capture_at_barrier(CycleInputBarrier(3, at(122), 0), eligible)
    assert normal.state == "normal"
    assert calls == ["read"]
    assert normal.recovery_episode_id is not None
    assert owner.complete_reconciliation(normal.recovery_episode_id)
    assert owner.capture_at_barrier(CycleInputBarrier(4, at(123), 0), eligible).state == "normal"
    assert calls == ["read"]


@settings(max_examples=35)
@given(st.integers(min_value=2, max_value=20), st.integers(min_value=0, max_value=20))
def test_fewer_than_half_affected_baselines_do_not_mint_power(size: int, supplied: int):
    owner, members = setup(size)
    affected = min(supplied, (size - 1) // 2)
    for index, member in enumerate(members):
        read(owner, member, 1, state="on" if index < affected else "off")
    assert owner.classify(at(1)).recovery_episode_id is None
