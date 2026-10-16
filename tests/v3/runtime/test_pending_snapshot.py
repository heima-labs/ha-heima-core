"""Stale overflow decisions cannot outlive pending queue/lease mutations."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import (
    BoundedPendingFacts,
    PendingFactSnapshot,
    prepare_pending_fact,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder


def item(n):
    fact = build_house_fact(
        fact_type="signal",
        value="on",
        where=Location("casa"),
        when=format_instant(datetime(2026, 10, 16, tzinfo=UTC)),
        source=FactSource("sensor", "sensor.a", None, None, None, "heima", "origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(1, n), "state")


def queue():
    return BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=8192)


def test_snapshot_is_factory_only_frozen_slotted_and_shares_prepared_objects():
    q = queue()
    a, b = item(1), item(2)
    q.try_append(a)
    q.try_append(b)
    lease = q.lease_through(a.candidate.order)
    view = q.snapshot()
    assert view.items == (a, b)
    assert view.items[0] is a and view.items[1] is b
    assert view.lease is lease
    assert view.queued_bytes == a.byte_size + b.byte_size
    assert view.capacity_bytes == 100_000
    assert view.reserved_bytes == 8192
    assert view.last_accepted == (b.candidate.order, b.fact.when)
    assert not hasattr(view, "__dict__")
    with pytest.raises(TypeError):
        PendingFactSnapshot()
    with pytest.raises(FrozenInstanceError):
        view.capacity_bytes = 1


def test_empty_and_drained_snapshots_preserve_high_water_and_original_view():
    q = queue()
    empty = q.snapshot()
    assert empty.items == ()
    assert empty.last_accepted is None
    assert empty.lease is None
    assert empty.queued_bytes == 0
    a = item(1)
    q.try_append(a)
    old = q.snapshot()
    lease = q.lease_through(a.candidate.order)
    q.acknowledge(lease)
    drained = q.snapshot()
    assert drained.items == () and drained.queued_bytes == 0
    assert drained.last_accepted == (a.candidate.order, a.fact.when)
    assert drained.lease is None
    assert old.items == (a,) and old.queued_bytes == a.byte_size
    for view in (empty, old):
        with pytest.raises(RuntimeError):
            q.require_snapshot(view)
    with pytest.raises(ValueError):
        q.try_append(a)
    q.require_snapshot(drained)


@pytest.mark.parametrize(
    "transition", ["append", "capacity", "same_capacity", "lease", "retry", "ack"]
)
def test_every_successful_mutation_rejects_previous_decision(transition):
    q = queue()
    a = item(1)
    q.try_append(a)
    lease = q.lease_through(a.candidate.order) if transition in ("retry", "ack") else None
    old = q.snapshot()
    q.require_snapshot(old)
    if transition == "append":
        assert q.try_append(item(2))
    elif transition == "capacity":
        q.publish_capacity(50_000)
    elif transition == "same_capacity":
        q.publish_capacity(100_000)
    elif transition == "lease":
        q.lease_through(a.candidate.order)
    elif transition == "retry":
        q.retry(lease)
    else:
        q.acknowledge(lease)
    with pytest.raises(RuntimeError):
        q.require_snapshot(old)
    q.require_snapshot(q.snapshot())


@pytest.mark.parametrize(
    "operation",
    ["read", "bad_capacity", "bad_append", "bad_lease", "bad_retry", "bad_ack", "wrong_snapshot"],
)
def test_reads_and_rejected_calls_leave_snapshot_current(operation):
    q = queue()
    a = item(1)
    q.try_append(a)
    old = q.snapshot()
    if operation == "read":
        assert q.pending_orders == (a.candidate.order,)
        q.snapshot()
    elif operation == "wrong_snapshot":
        with pytest.raises(TypeError):
            q.require_snapshot(None)
    else:
        with pytest.raises((ValueError, KeyError, TypeError)):
            if operation == "bad_capacity":
                q.publish_capacity(0)
            elif operation == "bad_append":
                q.try_append(a)
            elif operation == "bad_lease":
                q.lease_through(AppendOrder(2, 1))
            elif operation == "bad_retry":
                q.retry(None)
            else:
                q.acknowledge(None)
    q.require_snapshot(old)


@pytest.mark.parametrize("delta,accepted", [(-1, False), (0, True), (1, True)])
def test_capacity_boundary_invalidates_only_successful_append(delta, accepted):
    a = item(1)
    q = BoundedPendingFacts(capacity_bytes=a.byte_size + 8192 + delta, reserved_bytes=8192)
    old = q.snapshot()
    assert q.try_append(a) is accepted
    if accepted:
        with pytest.raises(RuntimeError):
            q.require_snapshot(old)
    else:
        q.require_snapshot(old)
        assert old.items == ()


def test_retry_and_budget_restore_never_revive_identical_old_state():
    q = queue()
    q.try_append(item(1))
    before = q.snapshot()
    lease = q.lease_through(AppendOrder(1, 1))
    q.retry(lease)
    q.publish_capacity(90_000)
    q.publish_capacity(before.capacity_bytes)
    after = q.snapshot()
    assert after.items == before.items
    assert after.queued_bytes == before.queued_bytes
    assert after.lease is before.lease is None
    assert after.capacity_bytes == before.capacity_bytes
    with pytest.raises(RuntimeError):
        q.require_snapshot(before)
    q.require_snapshot(after)


def test_identical_foreign_queue_snapshot_cannot_authorize_a_decision():
    first, second = queue(), queue()
    first.try_append(item(1))
    second.try_append(item(1))
    foreign = first.snapshot()
    assert foreign.items == second.snapshot().items
    with pytest.raises(RuntimeError):
        second.require_snapshot(foreign)
    first.require_snapshot(foreign)


@given(
    st.lists(
        st.sampled_from(["append", "budget", "lease", "retry", "ack", "read"]),
        min_size=1,
        max_size=50,
    )
)
@settings(max_examples=75, deadline=None)
def test_generated_transitions_never_accept_a_snapshot_from_an_earlier_state(operations):
    q = queue()
    snapshots = []
    generation = 0
    next_ordinal = 1
    active = None
    for op in operations:
        snapshots.append((generation, q.snapshot()))
        if op == "append":
            assert q.try_append(item(next_ordinal))
            next_ordinal += 1
            generation += 1
        elif op == "budget":
            q.publish_capacity(100_000)
            generation += 1
        elif op == "lease" and active is None and q.pending_orders:
            active = q.lease_through(q.pending_orders[-1])
            generation += 1
        elif op in ("retry", "ack") and active is not None:
            if op == "retry":
                q.retry(active)
            else:
                q.acknowledge(active)
            active = None
            generation += 1
        else:
            q.snapshot()
        for version, view in snapshots:
            if version == generation:
                q.require_snapshot(view)
            else:
                with pytest.raises(RuntimeError):
                    q.require_snapshot(view)


def test_empty_foreign_snapshot_is_rejected_before_first_append():
    first, second = queue(), queue()
    with pytest.raises(RuntimeError):
        second.require_snapshot(first.snapshot())


def test_repeated_retry_does_not_revive_a_previous_post_retry_snapshot():
    q = queue()
    q.try_append(item(1))
    first_lease = q.lease_through(AppendOrder(1, 1))
    q.retry(first_lease)
    old = q.snapshot()
    second_lease = q.lease_through(AppendOrder(1, 1))
    q.retry(second_lease)
    with pytest.raises(RuntimeError):
        q.require_snapshot(old)
    q.require_snapshot(q.snapshot())
