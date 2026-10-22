"""Layer 0 §4.1 previous-cycle values are exact, small and frozen."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner

ANCHOR = datetime(2026, 10, 22, tzinfo=UTC)
SOURCE = FactSource("sensor", "sensor.a")


def at(second):
    return format_instant(ANCHOR + timedelta(seconds=second))


def fact(room, second, *, available=True):
    return build_house_fact(
        fact_type="signal",
        where=Location("room", room_id=room),
        value="on" if available else None,
        when=at(second),
        source=SOURCE,
        confidence=1 if available else None,
        available=available,
    ).fact


def key(room):
    return fact_identity_key(fact(room, 0))


def test_initial_and_missing_previous_are_absent_not_unavailable():
    owner = PreviousCycleOwner((key("a"),))
    assert owner.snapshot().read(key("a")) is None
    with pytest.raises(KeyError):
        owner.snapshot().read(key("b"))
    owner.seal(1, at(1), ((key("a"), None),))
    assert owner.snapshot().read(key("a")) is None
    unavailable = fact("a", 2, available=False)
    owner.seal(2, at(2), ((key("a"), unavailable),))
    assert owner.snapshot().read(key("a")) is unavailable
    assert not owner.snapshot().read(key("a")).how.available


def test_frozen_snapshot_survives_next_cycle_and_generation_swap():
    a, b = key("a"), key("b")
    first_fact, second_fact = fact("a", 1), fact("a", 2)
    owner = PreviousCycleOwner((a,))
    owner.seal(1, at(1), ((a, first_fact),))
    frozen = owner.snapshot()
    owner.activate((a, b), frozenset())
    assert owner.snapshot().read(a) is first_fact
    assert owner.snapshot().read(b) is None
    owner.seal(2, at(2), ((a, second_fact), (b, None)))
    assert frozen.read(a) is first_fact
    assert owner.snapshot().read(a) is second_fact
    owner.activate((a, b), frozenset((a,)))
    assert owner.snapshot().read(a) is None
    assert frozen.read(a) is first_fact


@pytest.mark.parametrize(
    "finals,cycle,completed,exception",
    [
        ((), 1, 1, ValueError),
        (((key("a"), fact("a", 1)), (key("a"), None)), 1, 1, ValueError),
        (((key("b"), fact("b", 1)),), 1, 1, ValueError),
        (((key("a"), fact("b", 1)),), 1, 1, ValueError),
        (((key("a"), fact("a", 2)),), 1, 1, ValueError),
        (((key("a"), fact("a", 1)),), 0, 1, ValueError),
    ],
)
def test_invalid_final_inventory_never_replaces_snapshot(finals, cycle, completed, exception):
    owner = PreviousCycleOwner((key("a"),))
    before = owner.snapshot()
    with pytest.raises(exception):
        owner.seal(cycle, at(completed), finals)
    assert owner.snapshot().records == before.records


@pytest.mark.parametrize(
    "survives,impacted,expected",
    [
        (True, False, True),
        (False, False, False),
        (True, True, False),
        (False, True, False),
    ],
)
def test_activation_requires_both_survival_and_no_impact(survives, impacted, expected):
    a = key("a")
    owner = PreviousCycleOwner((a,))
    original = fact("a", 1)
    owner.seal(1, at(1), ((a, original),))
    owner.activate((a,) if survives else (), frozenset((a,)) if impacted else frozenset())
    if survives:
        assert (owner.snapshot().read(a) is original) is expected
    else:
        assert a not in owner.snapshot().declared


@given(st.lists(st.booleans(), max_size=8))
@settings(max_examples=24)
def test_generated_final_inventory_is_exact_and_missing_stays_absent(present):
    keys = tuple(key(f"r{number}") for number in range(len(present)))
    owner = PreviousCycleOwner(keys)
    finals = tuple(
        (state_key, fact(f"r{number}", 1) if included else None)
        for number, (state_key, included) in enumerate(zip(keys, present, strict=True))
    )
    snapshot = owner.seal(1, at(1), finals)
    assert len(snapshot.records) == sum(present)
    for state_key, included in zip(keys, present, strict=True):
        assert (snapshot.read(state_key) is not None) is included
