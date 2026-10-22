"""Incremental intake supplies exact CA4-151 availability counters."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.recovery_availability import assess_recovery_availability
from custom_components.heima.v3.runtime.recovery_observation_intake import RecoveryObservationIntake

START = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
READ = EvidenceInstant("2026-10-22T12:00:02.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:03.000000+00:00")


def make_intake(size):
    members = tuple(RecoveryObservationMember(f"sensor.{index}", "sensor") for index in range(size))
    return RecoveryObservationIntake(build_recovery_observation_set("generation", members), START)


def test_unread_members_count_unavailable_until_each_first_fresh_read():
    owner = make_intake(3)
    members = owner.observation_set.members
    initial = owner.cycle_input(START)
    assert (initial.unread_count, initial.unavailable_count) == (3, 3)
    owner.read_fresh(members[0], True, READ)
    owner.read_fresh(members[1], False, READ)
    partial = owner.cycle_input(READ)
    assert (partial.unread_count, partial.unavailable_count) == (1, 2)
    assert partial.last_availability_transition_at == READ
    assert assess_recovery_availability(partial).state == "startup_recovery"
    owner.read_fresh(members[2], True, LATER)
    complete = owner.cycle_input(LATER)
    assert (complete.unread_count, complete.unavailable_count) == (0, 1)
    assert assess_recovery_availability(complete).state == "recovery_settling"


def test_repeated_read_is_idempotent_and_true_false_transition_is_counted():
    owner = make_intake(1)
    member = owner.observation_set.members[0]
    owner.read_fresh(member, True, READ)
    owner.read_fresh(member, True, LATER)
    assert owner.cycle_input(LATER).last_availability_transition_at == READ
    owner.read_fresh(member, False, LATER)
    snapshot = owner.cycle_input(LATER)
    assert (snapshot.unread_count, snapshot.unavailable_count) == (0, 1)
    assert snapshot.last_availability_transition_at == LATER


def test_first_unavailable_read_has_no_availability_transition():
    owner = make_intake(1)
    member = owner.observation_set.members[0]
    owner.read_fresh(member, False, READ)
    snapshot = owner.cycle_input(READ)
    assert (snapshot.unread_count, snapshot.unavailable_count) == (0, 1)
    assert snapshot.last_availability_transition_at is None


def test_foreign_member_or_backward_time_is_rejected_without_changing_counts():
    owner = make_intake(1)
    foreign = RecoveryObservationMember("foreign", "sensor")
    with pytest.raises(ValueError, match="outside"):
        owner.read_fresh(foreign, True, READ)
    member = owner.observation_set.members[0]
    owner.read_fresh(member, True, LATER)
    with pytest.raises(ValueError, match="backward"):
        owner.read_fresh(member, False, READ)
    assert owner.cycle_input(LATER).unavailable_count == 0


def test_empty_set_and_invalid_availability():
    empty = make_intake(0).cycle_input(START)
    assert (empty.unread_count, empty.unavailable_count) == (0, 0)
    owner = make_intake(1)
    with pytest.raises(TypeError, match="boolean"):
        owner.read_fresh(owner.observation_set.members[0], 1, READ)
    assert owner.cycle_input(READ).unread_count == 1


@settings(max_examples=50)
@given(st.lists(st.booleans(), min_size=1, max_size=30))
def test_repeated_updates_to_one_member_keep_counts_bounded_and_current(values):
    owner = make_intake(1)
    member = owner.observation_set.members[0]
    for available in values:
        owner.read_fresh(member, available, READ)
    snapshot = owner.cycle_input(READ)
    assert snapshot.unread_count == 0
    assert snapshot.unavailable_count == (0 if values[-1] else 1)
