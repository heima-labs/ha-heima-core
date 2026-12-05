"""Layer-0 committed state delivery stays outside the cycle and coalesces."""

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.committed_state_observers import (
    CommittedStateObservers,
    CommittedStateSubscription,
)

WHEN = "2026-11-02T00:00:00.000000+00:00"
ROOM = Location("room", room_id="lab")
KEY = state_identity_key("room.signal", ROOM)


def fact(value, *, available=True):
    return build_house_fact(
        fact_type="room.signal",
        value=value,
        where=ROOM,
        when=WHEN,
        source=FactSource("semantic_resolver", "lab", correlation_id="cycle"),
        confidence=1 if available else None,
        available=available,
    ).fact


@pytest.mark.asyncio
async def test_first_delivery_then_changed_fingerprint_and_availability():
    hub = CommittedStateObservers()
    seen = []
    hub.redeclare(((CommittedStateSubscription("layer8.room.lab", KEY), seen.append),))
    current = {}
    hub.publish(WHEN, current.get)
    assert seen == []  # delivery is asynchronous, even for the first cycle
    assert [(slot.subscription.subscriber_id, slot.pending) for slot in hub.slots] == [
        ("layer8.room.lab", True)
    ]
    await asyncio.sleep(0)
    assert hub.slots[0].pending is False
    assert hub.slots[0].last_delivered_cycle_when == WHEN
    assert hub.slots[0].failure_count == 0
    assert [(change.fact, change.cycle_when) for change in seen] == [(None, WHEN)]
    current[KEY] = SimpleNamespace(fact=fact("present"))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(seen) == 2
    assert seen[-1].fact.value == "present"
    current[KEY] = SimpleNamespace(fact=fact("stale", available=False))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(seen) == 3 and not seen[-1].fact.how.available


@pytest.mark.asyncio
async def test_latest_commit_replaces_pending_and_removed_subscriber_is_not_called():
    hub = CommittedStateObservers()
    seen = []
    hub.redeclare(((CommittedStateSubscription("room", KEY), seen.append),))
    current = {KEY: SimpleNamespace(fact=fact("absent"))}
    hub.publish(WHEN, current.get)
    current[KEY] = SimpleNamespace(fact=fact("present"))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert [change.fact.value for change in seen] == ["present"]
    current[KEY] = SimpleNamespace(fact=fact("absent"))
    hub.publish(WHEN, current.get)
    hub.redeclare(())
    await asyncio.sleep(0)
    assert len(seen) == 1


@pytest.mark.asyncio
async def test_subscriber_failure_does_not_stop_other_or_later_delivery(caplog):
    hub = CommittedStateObservers()
    other = []

    def fail(_change):
        raise RuntimeError("subscriber failed")

    hub.redeclare(
        (
            (CommittedStateSubscription("bad", KEY), fail),
            (CommittedStateSubscription("good", KEY), other.append),
        )
    )
    current = {KEY: SimpleNamespace(fact=fact("present"))}
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    current[KEY] = SimpleNamespace(fact=fact("absent"))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(other) == 2 and "subscriber bad failed" in caplog.text
    assert [(slot.last_delivered_cycle_when, slot.failure_count) for slot in hub.slots] == [
        (WHEN, 2),
        (WHEN, 0),
    ]


@pytest.mark.asyncio
@settings(deadline=None)
@given(st.lists(st.sampled_from(("present", "absent")), min_size=1, max_size=12))
async def test_coalescing_property_delivers_only_latest_before_loop_turn(values):
    hub = CommittedStateObservers()
    seen = []
    hub.redeclare(((CommittedStateSubscription("room", KEY), seen.append),))
    current = {}
    for value in values:
        current[KEY] = SimpleNamespace(fact=fact(value))
        hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(seen) == 1 and seen[0].fact.value == values[-1]


@pytest.mark.asyncio
async def test_redeclaration_retains_unchanged_slot_and_replaces_changed_key():
    hub = CommittedStateObservers()
    first, second = [], []
    hub.redeclare(((CommittedStateSubscription("same", KEY), first.append),))
    current = {KEY: SimpleNamespace(fact=fact("present"))}
    hub.publish(WHEN, current.get)
    hub.redeclare(((CommittedStateSubscription("same", KEY), second.append),))
    await asyncio.sleep(0)
    assert first == [] and [change.fact.value for change in second] == ["present"]
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(second) == 1
    assert hub.slots[0].last_delivered_cycle_when == WHEN
    assert hub.slots[0].failure_count == 0

    other_key = state_identity_key("room.signal", Location("room", room_id="other"))
    hub.redeclare(((CommittedStateSubscription("same", other_key), second.append),))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert second[-1].fact_key == other_key and second[-1].fact is None


@pytest.mark.asyncio
async def test_unchanged_first_subscriber_does_not_skip_changed_second():
    hub = CommittedStateObservers()
    first, second = [], []
    other_key = state_identity_key("room.signal", Location("room", room_id="other"))
    hub.redeclare(
        (
            (CommittedStateSubscription("first", KEY), first.append),
            (CommittedStateSubscription("second", other_key), second.append),
        )
    )
    current = {}
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    current[other_key] = SimpleNamespace(fact=fact("present"))
    hub.publish(WHEN, current.get)
    await asyncio.sleep(0)
    assert len(first) == 1
    assert len(second) == 2 and second[-1].fact_key == other_key


def test_duplicate_subscriber_id_rejected():
    hub = CommittedStateObservers()
    subscription = CommittedStateSubscription("same", KEY)
    with pytest.raises(ValueError):
        hub.redeclare(((subscription, lambda _change: None), (subscription, lambda _change: None)))


def test_one_pending_delivery_is_scheduled_per_subscriber():
    hub = CommittedStateObservers()
    seen = []
    scheduled = []
    hub.redeclare(((CommittedStateSubscription("room", KEY), seen.append),))
    current = {KEY: SimpleNamespace(fact=fact("absent"))}
    loop = SimpleNamespace(call_soon=lambda callback, *args: scheduled.append((callback, args)))
    with patch.object(asyncio, "get_running_loop", return_value=loop):
        hub.publish(WHEN, current.get)
        current[KEY] = SimpleNamespace(fact=fact("present"))
        hub.publish(WHEN, current.get)
        assert len(scheduled) == 1
        callback, args = scheduled.pop()
        callback(*args)
        assert [change.fact.value for change in seen] == ["present"]
        current[KEY] = SimpleNamespace(fact=fact("absent"))
        hub.publish(WHEN, current.get)
        assert len(scheduled) == 1
