"""CA4-151 startup, degraded and settling boundaries without HA access."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.runtime.recovery_availability import (
    RecoveryAvailabilityInput,
    assess_recovery_availability,
)

START = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def at(seconds: int) -> EvidenceInstant:
    return format_instant(datetime(2026, 10, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds))


def assess(
    seconds: int,
    members: int,
    unread: int,
    unavailable: int,
    previous: str = "startup_recovery",
    settling: int | None = None,
    transition: int | None = None,
):
    return assess_recovery_availability(
        RecoveryAvailabilityInput(
            START,
            at(seconds),
            members,
            unread,
            unavailable,
            at(transition) if transition is not None else None,
            previous,
            at(settling) if settling is not None else None,
        )
    )


@pytest.mark.parametrize(
    ("members", "unavailable", "expected"),
    [
        (10, 4, "recovery_settling"),
        (10, 5, "degraded_recovery"),
        (3, 1, "recovery_settling"),
        (3, 2, "degraded_recovery"),
        (1, 1, "recovery_settling"),
        (0, 0, "recovery_settling"),
    ],
)
def test_degraded_threshold_from_spec(members, unavailable, expected):
    assert assess(60, members, 0, unavailable).state == expected


def test_startup_exits_on_all_first_reads_or_exact_60_seconds():
    assert assess(2, 3, 1, 1).state == "startup_recovery"
    assert assess(2, 3, 0, 1).state == "recovery_settling"
    assert assess(59, 3, 1, 2).state == "startup_recovery"
    assert assess(60, 3, 1, 2).state == "degraded_recovery"


def test_settling_requires_120_seconds_without_degrade_or_transition():
    assert assess(100, 10, 0, 4, "degraded_recovery").state == "recovery_settling"
    assert assess(219, 10, 0, 4, "recovery_settling", settling=100).state == "recovery_settling"
    assert assess(220, 10, 0, 4, "recovery_settling", settling=100).state == "normal"
    restarted = assess(219, 10, 0, 4, "recovery_settling", settling=100, transition=219)
    assert restarted.settling_since == at(219)
    assert assess(338, 10, 0, 4, "recovery_settling", settling=219).state == "recovery_settling"
    assert assess(339, 10, 0, 4, "recovery_settling", settling=219).state == "normal"
    assert assess(220, 10, 0, 5, "recovery_settling", settling=100).state == "degraded_recovery"


def test_unavailable_but_stable_member_does_not_block_normal():
    assert assess(180, 10, 0, 1, "recovery_settling", settling=60).state == "normal"
    assert assess(180, 10, 0, 1, "normal").state == "normal"


@settings(max_examples=60)
@given(st.integers(min_value=0, max_value=100), st.integers(min_value=0, max_value=100))
def test_more_unavailable_members_never_remove_degradation(members, extra):
    size = members + extra
    if size < 2:
        return
    threshold = max(2, (size + 1) // 2)
    at_threshold = assess(60, size, 0, threshold).state
    assert at_threshold == "degraded_recovery"
    assert assess(60, size, 0, size).state == "degraded_recovery"


def test_invalid_accounting_or_time_is_rejected():
    with pytest.raises(ValueError, match="inconsistent"):
        assess(60, 2, 2, 1)
    with pytest.raises(ValueError, match="outside process"):
        assess(60, 2, 0, 0, transition=61)
