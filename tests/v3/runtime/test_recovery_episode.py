"""CA4-151/152 episode precedence and one-time reconciliation gate."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.runtime.recovery_availability import RecoveryAvailabilityInput
from custom_components.heima.v3.runtime.recovery_episode import RecoveryEpisodeOwner

START = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def at(seconds: int) -> EvidenceInstant:
    return format_instant(datetime(2026, 10, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds))


def cycle(
    owner: RecoveryEpisodeOwner,
    seconds: int,
    *,
    members: int = 4,
    unread: int = 0,
    unavailable: int = 0,
    transition: int | None = None,
    power: bool = False,
):
    return owner.advance(
        RecoveryAvailabilityInput(
            START,
            at(seconds),
            members,
            unread,
            unavailable,
            at(transition) if transition is not None else None,
        ),
        power_evidence=power,
    )


def test_startup_has_precedence_but_keeps_power_episode():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    initial = cycle(owner, 1, unread=1, unavailable=1, power=True)
    assert initial.state == "startup_recovery"
    assert initial.recovery_episode_id
    assert not initial.reconciliation_ready
    after_startup = cycle(owner, 2)
    assert after_startup.state == "power_recovery"
    assert after_startup.recovery_episode_id == initial.recovery_episode_id
    assert cycle(owner, 3).state == "recovery_settling"


def test_degraded_precedes_power_and_clears_directly_to_settling():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    simultaneous = cycle(owner, 60, unread=1, unavailable=2, power=True)
    assert simultaneous.state == "degraded_recovery"
    assert simultaneous.recovery_episode_id
    assert not owner.complete_reconciliation(simultaneous.recovery_episode_id)
    clearing = cycle(owner, 61, unavailable=1, transition=61)
    assert clearing.state == "recovery_settling"
    assert clearing.recovery_episode_id == simultaneous.recovery_episode_id
    assert cycle(owner, 180, unavailable=1).state == "recovery_settling"
    normal = cycle(owner, 181, unavailable=1)
    assert normal.state == "normal"
    assert normal.reconciliation_ready
    assert cycle(owner, 182, unavailable=1).reconciliation_ready
    assert owner.complete_reconciliation(simultaneous.recovery_episode_id)
    assert not owner.complete_reconciliation(simultaneous.recovery_episode_id)


def test_degradation_during_open_episode_retains_id_and_never_returns_to_power():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    first = cycle(owner, 2, power=True)
    assert first.state == "power_recovery"
    assert cycle(owner, 3, unavailable=2).state == "degraded_recovery"
    clearing = cycle(owner, 4, unavailable=1, transition=4)
    assert clearing.state == "recovery_settling"
    assert clearing.recovery_episode_id == first.recovery_episode_id
    assert cycle(owner, 124, unavailable=1).state == "normal"


def test_repeated_evidence_during_episode_does_not_mint_another_id():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    first = cycle(owner, 2, power=True)
    repeated = cycle(owner, 3, power=True)
    assert repeated.state == "recovery_settling"
    assert repeated.recovery_episode_id == first.recovery_episode_id
    normal = cycle(owner, 123, power=True)
    assert normal.state == "normal"
    assert normal.recovery_episode_id == first.recovery_episode_id
    assert owner.complete_reconciliation(first.recovery_episode_id)
    assert not owner.complete_reconciliation(first.recovery_episode_id)
    later = cycle(owner, 124, power=True)
    assert later.state == "power_recovery"
    assert later.recovery_episode_id != first.recovery_episode_id


def test_plain_restart_has_no_power_episode_or_reconciliation():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    assert cycle(owner, 2).state == "recovery_settling"
    normal = cycle(owner, 122)
    assert normal.state == "normal"
    assert normal.recovery_episode_id is None
    assert not normal.reconciliation_ready
    assert not owner.complete_reconciliation("absent")


def test_transition_at_119_seconds_restarts_settling_window():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    cycle(owner, 2, power=True)
    cycle(owner, 3)
    assert cycle(owner, 121, transition=121).state == "recovery_settling"
    assert cycle(owner, 240).state == "recovery_settling"
    assert cycle(owner, 241).state == "normal"


@settings(max_examples=40)
@given(st.integers(min_value=2, max_value=80), st.integers(min_value=0, max_value=80))
def test_degraded_precedence_never_erases_a_minted_episode(size: int, supplied: int):
    unavailable = max((size + 1) // 2, 2)
    if unavailable > size:
        return
    owner = RecoveryEpisodeOwner(START, run_id=f"run-{supplied}")
    decision = cycle(owner, 60, members=size, unavailable=unavailable, power=True)
    assert decision.state == "degraded_recovery"
    assert decision.recovery_episode_id is not None


def test_invalid_evidence_and_backward_cycle_do_not_mutate_episode():
    owner = RecoveryEpisodeOwner(START, run_id="run-a")
    first = cycle(owner, 2, power=True)
    with pytest.raises(TypeError, match="boolean"):
        owner.advance(RecoveryAvailabilityInput(START, at(3), 4, 0, 0, None), power_evidence=1)
    with pytest.raises(ValueError, match="backward"):
        cycle(owner, 1)
    assert cycle(owner, 3).recovery_episode_id == first.recovery_episode_id
