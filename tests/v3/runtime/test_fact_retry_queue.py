"""Joint loss ownership and reconciliation with a single writer attempt, L0 §4.6."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactQueueAttempt, FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import (
    BoundedPendingFacts,
    prepare_pending_fact,
)
from custom_components.heima.v3.runtime.queue_loss import GLOBAL_LOSS_RESERVE_BYTES as RESERVE
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding, StreamQueueLoss
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration

WHERE = Location("casa")
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")


def instant(n):
    return format_instant(datetime(2026, 10, 16, tzinfo=UTC) + timedelta(seconds=n))


def item(n, *, kind="state", key="a", text=500, ordinal=1):
    fact = build_house_fact(
        fact_type="signal." + key,
        value="x" * text,
        where=WHERE,
        when=instant(n),
        source=SOURCE,
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(n, ordinal), kind)


def bindings():
    return tuple(
        LossStreamBinding(kind + "." + key, kind, "signal." + key, WHERE)
        for kind in ("state", "event")
        for key in "abc"
    )


def test_reconfigure_retains_old_binding_for_pending_overflow_and_drain():
    old = item(1)
    other = item(2, key="b")
    q = FactRetryQueue(
        (LossStreamBinding("state.a", "state", "signal.a", WHERE),),
        capacity_bytes=RESERVE + old.byte_size + other.byte_size + marker_size(),
    )
    q.admit(old)
    q.reconfigure((LossStreamBinding("state.b", "state", "signal.b", WHERE),))
    q.admit(other)
    q.admit(item(3))
    assert q.stream_losses == (StreamQueueLoss("state.a", instant(1), instant(1)),)
    attempt = q.lease_through(AppendOrder(3, 1))
    assert attempt.lease is not None
    assert attempt.lease.items == (other, item(3))
    q.acknowledge(attempt)
    assert q.pending_orders == ()


def test_reconfigure_rejects_conflicting_binding_without_changing_inventory():
    q = FactRetryQueue(
        (LossStreamBinding("state.a", "state", "signal.a", WHERE),),
        capacity_bytes=100_000,
    )
    with pytest.raises(ValueError, match="conflicting"):
        q.reconfigure((LossStreamBinding("other-ref", "state", "signal.a", WHERE),))
    with pytest.raises(ValueError, match="different streams"):
        q.reconfigure((LossStreamBinding("state.a", "state", "signal.b", WHERE),))
    q.admit(item(1))
    assert q.pending_orders == orders(1)


def test_reconfigure_keeps_unchanged_binding_and_adds_new_one():
    same = LossStreamBinding("state.a", "state", "signal.a", WHERE)
    added = LossStreamBinding("state.b", "state", "signal.b", WHERE)
    q = FactRetryQueue((same,), capacity_bytes=100_000)
    q.reconfigure((same, added))
    q.admit(item(1))
    q.admit(item(2, key="b"))
    assert q.pending_orders == orders(1, 2)


def queue(capacity=100_000):
    return FactRetryQueue(bindings(), capacity_bytes=capacity)


def marker_size(ref="state.a"):
    return len(StreamQueueLoss(ref, instant(1), instant(1)).projection().canonical_bytes)


def orders(*ns):
    return tuple(AppendOrder(n, 1) for n in ns)


def completed(n, ordinals=0):
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(
        lambda: generation, lambda _: None, last_cycle_id=n - 1
    )
    cycle = coordinator.begin_cycle(instant(n), "closure")
    coordinator.capture_input_barrier(cycle)
    for _ in range(ordinals):
        coordinator.allocate_order(cycle)
    return coordinator.complete_cycle(cycle)


@pytest.mark.parametrize("offset,kept", [(-1, False), (0, True), (1, True)])
def test_exact_capacity_admission_accounts_fixed_reserve(offset, kept):
    a = item(1)
    q = queue(RESERVE + a.byte_size + offset)
    outcome = q.admit(a)
    assert outcome.retained is kept
    assert outcome.discarded == (() if kept else orders(1))
    assert q.pending_orders == (orders(1) if kept else ())
    assert q.accounted_bytes <= q.capacity_bytes
    assert q.queued_bytes <= q.accounted_bytes
    assert (q.global_loss is None) is kept


def test_state_collapse_applies_loss_and_marker_reserve_atomically():
    a, b, newer = item(1), item(2, key="b"), item(3)
    q = queue(RESERVE + a.byte_size + b.byte_size + marker_size())
    q.admit(a)
    q.admit(b)
    assert q.queued_facts == (a, b)
    outcome = q.admit(newer)
    assert outcome.retained and outcome.discarded == orders(1)
    assert q.pending_orders == orders(2, 3)
    assert q.queued_facts == (b, newer)
    assert q.stream_losses == (StreamQueueLoss("state.a", instant(1), instant(1)),)
    assert q.global_loss is None
    assert q.discarded_by_stream == {"state.a": 1}
    assert q.global_discarded_counts == (0, 0)
    assert q.queued_bytes == b.byte_size + newer.byte_size + marker_size()
    assert q.accounted_bytes == q.queued_bytes + RESERVE


@pytest.mark.parametrize("completion", ["ack", "retry"])
def test_overflow_during_write_keeps_pinned_bytes_and_never_resurrects_loss(completion):
    a, b, newer = item(1), item(2, key="b"), item(3)
    q = queue(RESERVE + a.byte_size + b.byte_size + marker_size())
    q.admit(a)
    q.admit(b)
    attempt = q.lease_through(a.candidate.order)
    assert attempt.lease.items[0] is a
    q.admit(newer)
    assert q.detached_in_flight_bytes == a.byte_size
    assert q.pending_orders == orders(2, 3)
    assert q.accounted_bytes <= q.capacity_bytes
    with pytest.raises(RuntimeError):
        q.lease_through(newer.candidate.order)
    if completion == "ack":
        q.acknowledge(attempt)
    else:
        q.retry(attempt)
    assert q.detached_in_flight_bytes == 0
    assert q.pending_orders == orders(2, 3)
    assert len(q.stream_losses) == 1  # Old attempt predates the loss declaration.
    followup = q.lease_through(newer.candidate.order)
    assert followup.lease.items == (b, newer)
    assert followup.stream_losses == q.stream_losses


def test_growing_stream_loss_is_not_cleared_by_older_ack():
    event, b, c = item(1, kind="event"), item(2, key="b"), item(3, key="c")
    q = queue(RESERVE + b.byte_size + c.byte_size + marker_size("event.a"))
    q.admit(event)
    q.admit(b)
    q.admit(c)
    old_marker = q.stream_losses[0]
    attempt = q.lease_through(b.candidate.order)
    q.admit(item(4, kind="event"))
    assert q.stream_losses == (StreamQueueLoss("event.a", instant(1), instant(4)),)
    assert q.discarded_by_stream == {"event.a": 2}
    assert q.stream_losses[0] is not old_marker
    q.acknowledge(attempt)
    assert q.pending_orders == orders(3)
    assert q.stream_losses[0].last_lost_at == instant(4)
    current = q.lease_through(AppendOrder(4, 1))  # End was discarded.
    assert current.lease.items == (c,)
    q.acknowledge(current)
    assert q.stream_losses == ()
    assert q.accounted_bytes == RESERVE


def test_success_clears_only_unchanged_markers_and_releases_their_reserved_bytes():
    a, b = item(1), item(2)
    q = queue(RESERVE + b.byte_size + marker_size())
    q.admit(a)
    q.admit(b)
    attempt = q.lease_through(b.candidate.order)
    q.acknowledge(attempt)
    assert q.stream_losses == () and q.pending_orders == ()
    assert q.queued_bytes == 0 and q.accounted_bytes == RESERVE
    assert q.admit(item(3)).retained


def test_new_global_version_cannot_be_cleaned_by_old_attempt_or_close_on_ack():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.lease_through(AppendOrder(1, 1))
    assert old.lease is None and old.global_loss is q.global_loss
    q.admit(item(2))
    current_global = q.global_loss
    assert current_global.invalidation_order == AppendOrder(2, 1)
    q.acknowledge(old)
    current = q.lease_through(AppendOrder(2, 1))
    assert current.global_loss is current_global
    q.retry(current)
    retry = q.lease_through(AppendOrder(2, 1))
    with pytest.raises(RuntimeError):
        q.acknowledge(current)
    q.acknowledge(retry)
    assert q.global_loss is current_global  # Still open, never a baseline proof.
    with pytest.raises(KeyError):
        q.lease_through(AppendOrder(2, 1))
    q.admit(item(3, kind="event"))
    assert q.global_loss.invalidation_order == AppendOrder(2, 1)
    assert q.global_loss.last_lost_at == instant(3)
    assert q.global_discarded_counts == (3, 0)
    assert q.discarded_by_stream == {}
    assert q.lease_through(AppendOrder(3, 1)).global_loss is q.global_loss


def test_same_instant_additional_global_loss_is_dirty_even_if_value_equal():
    q = queue(RESERVE)
    q.admit(item(1))
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    before = q.global_loss
    q.admit(item(1, ordinal=2, kind="event"))
    assert q.global_loss == before
    assert q.lease_through(AppendOrder(1, 2)).global_loss is q.global_loss


def test_closure_cut_keeps_later_overflow_in_a_new_global_epoch():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    q.begin_global_closure(completed(2, 1), old)
    assert q.admit(item(3, kind="event")).discarded == orders(3)
    assert q.closure_new_epoch_count == 1
    assert q.global_discarded_counts == (1, 0)
    assert q.discarded_by_stream == {}
    assert q.global_loss.first_lost_at == instant(3)
    assert q.global_loss.invalidation_order == AppendOrder(3, 1)
    with pytest.raises(RuntimeError):
        q.lease_through(AppendOrder(3, 1))
    q.complete_global_closure()
    with pytest.raises(RuntimeError):
        q.lease_through(AppendOrder(3, 1))
    opening = q.lease_new_epoch_opening()
    assert opening.lease is None and opening.global_loss is q.global_loss
    q.acknowledge(opening)
    assert q.global_loss is not None
    previous = q.global_loss
    q.begin_global_closure(completed(4), previous)
    q.admit(item(5, kind="event"))
    assert q.closure_new_epoch_count == 2
    assert q.global_discarded_counts == (1, 0)


def test_closure_cannot_start_with_unsettled_prefix_or_active_attempt():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    q.publish_capacity(100_000)
    q.admit(item(2))
    with pytest.raises(ValueError):
        q.begin_global_closure(completed(2, 1), old)
    active = q.lease_through(AppendOrder(2, 1))
    with pytest.raises(RuntimeError):
        q.begin_global_closure(completed(2, 1), old)
    q.acknowledge(active)
    q.begin_global_closure(completed(2, 1), old)


def test_closure_requires_durable_old_marker_and_later_completed_cycle():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    with pytest.raises(ValueError, match="acknowledged"):
        q.begin_global_closure(completed(2), old)
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    with pytest.raises(ValueError, match="follow global invalidation"):
        q.begin_global_closure(completed(1, 1), old)
    q.begin_global_closure(completed(2), old)


def test_ordinary_later_eviction_becomes_global_and_facts_wait_for_opening():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    a, newer = item(3), item(4)
    q.publish_capacity(RESERVE + a.byte_size + marker_size())
    q.begin_global_closure(completed(2), old)
    q.admit(a)
    outcome = q.admit(newer)
    assert outcome.discarded == orders(3)
    assert q.pending_orders == orders(4)
    assert q.stream_losses == ()
    assert q.global_loss.first_lost_at == instant(3)
    assert q.global_loss.invalidation_order == AppendOrder(4, 1)
    q.complete_global_closure()
    with pytest.raises(RuntimeError):
        q.lease_through(AppendOrder(4, 1))
    opening = q.lease_new_epoch_opening()
    assert opening.lease is None
    q.retry(opening)
    with pytest.raises(RuntimeError):
        q.lease_through(AppendOrder(4, 1))
    opening = q.lease_new_epoch_opening()
    q.acknowledge(opening)
    assert q.lease_through(AppendOrder(4, 1)).lease.items == (newer,)


def test_closure_rejects_late_prefix_admission_and_requires_commit_settlement():
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    q.begin_global_closure(completed(2, 1), old)
    with pytest.raises(ValueError):
        q.admit(item(2))
    with pytest.raises(RuntimeError):
        q.begin_global_closure(completed(3), old)
    with pytest.raises(RuntimeError):
        q.lease_new_epoch_opening()
    q.complete_global_closure()
    assert q.global_loss is None


@settings(max_examples=30, deadline=None)
@given(st.integers(min_value=3, max_value=100), st.sampled_from(("state", "event")))
def test_generated_later_loss_never_extends_closing_epoch(cycle_id, kind):
    q = queue(RESERVE)
    q.admit(item(1))
    old = q.global_loss
    q.acknowledge(q.lease_through(AppendOrder(1, 1)))
    q.begin_global_closure(completed(2), old)
    q.admit(item(cycle_id, kind=kind))
    assert q.closing_global_loss is old
    assert q.global_loss is not old
    assert q.global_loss.first_lost_at == instant(cycle_id)
    assert q.global_loss.invalidation_order == AppendOrder(cycle_id, 1)
    assert q.accounted_bytes <= q.capacity_bytes


def test_stream_attempt_followed_by_global_collapse_cannot_erase_new_epoch():
    a, b = item(1), item(2)
    q = queue(RESERVE + b.byte_size + marker_size())
    q.admit(a)
    q.admit(b)
    old = q.lease_through(b.candidate.order)
    assert old.stream_losses
    q.publish_capacity(RESERVE)
    assert q.pending_orders == orders(2)  # Budget publication does not evict.
    q.admit(item(3))
    assert q.pending_orders == () and q.stream_losses == ()
    assert q.global_loss.first_lost_at == instant(1)
    assert q.detached_in_flight_bytes == b.byte_size
    q.acknowledge(old)
    current = q.lease_through(AppendOrder(3, 1))
    assert current.global_loss is q.global_loss


def test_events_keep_multiplicity_and_attempt_ack_preserves_newer_facts():
    q = queue()
    a, b, c = (item(1, kind="event", ordinal=n) for n in (1, 2, 3))
    q.admit(a)
    q.admit(b)
    attempt = q.lease_through(a.candidate.order)
    q.admit(c)
    q.acknowledge(attempt)
    assert q.pending_orders == (b.candidate.order, c.candidate.order)
    assert q.queued_bytes == b.byte_size + c.byte_size


@pytest.mark.parametrize("kind", ["state", "event"])
def test_discarded_input_consumes_high_water_and_rejects_reuse(kind):
    q = queue(RESERVE)
    a = item(1, kind=kind)
    q.admit(a)
    before = q.global_loss
    with pytest.raises(ValueError):
        q.admit(a)
    assert q.global_loss is before
    q.admit(item(2, kind=kind))


def test_unknown_binding_rejects_before_mutation():
    q = queue()
    with pytest.raises(KeyError):
        q.admit(item(1, key="unknown"))
    assert q.pending_orders == () and q.queued_bytes == 0
    assert q.admit(item(1)).retained


@pytest.mark.parametrize("bad,error", [(RESERVE - 1, ValueError)])
def test_bad_budget_rejected_at_construction_and_publication(bad, error):
    with pytest.raises(error):
        queue(bad)
    q = queue()
    q.admit(item(1))
    with pytest.raises(error):
        q.publish_capacity(bad)
    assert q.capacity_bytes == 100_000 and q.pending_orders == orders(1)


def test_attempts_are_factory_only_frozen_slotted_and_foreign_or_duplicate_reject():
    first, second = queue(), queue()
    a = item(1)
    first.admit(a)
    second.admit(a)
    own, foreign = first.lease_through(a.candidate.order), second.lease_through(a.candidate.order)
    with pytest.raises(TypeError):
        FactQueueAttempt()
    assert not hasattr(own, "__dict__")
    with pytest.raises(FrozenInstanceError):
        own.global_loss = None
    for call in (first.retry, first.acknowledge):
        with pytest.raises(RuntimeError):
            call(foreign)
    first.acknowledge(own)
    with pytest.raises(RuntimeError):
        first.acknowledge(own)
    second.retry(foreign)


@pytest.mark.parametrize("kind", ["empty", "records", "streams", "global"])
def test_empty_attempt_decision_mcdc(kind):
    # A=no selected record, B=no stream markers, C=no dirty global.
    # TTT rejects; FTT / TFT / TTF independently flip A / B / C.
    a, b = item(1), item(2)
    if kind == "global":
        q = queue(RESERVE)
        q.admit(a)
        end = a.candidate.order
    elif kind == "streams":
        q = queue(RESERVE + b.byte_size + marker_size())
        q.admit(a)
        q.admit(b)
        q.acknowledge(q.lease_through(b.candidate.order))
        # Make a marker-only state by losing a newer event, with a smaller
        # event payload so its marker fits while the oversized event cannot.
        q.admit(item(3, kind="event", text=5000))
        end = AppendOrder(3, 1)
    else:
        q = queue()
        q.admit(a)
        if kind == "empty":
            q.acknowledge(q.lease_through(a.candidate.order))
        end = a.candidate.order
    if kind == "empty":
        with pytest.raises(KeyError):
            q.lease_through(end)
    else:
        attempt = q.lease_through(end)
        assert (attempt.lease is not None) is (kind == "records")
        assert bool(attempt.stream_losses) is (kind == "streams")
        assert (attempt.global_loss is not None) is (kind == "global")


def test_prefix_end_selects_before_at_after_without_full_snapshot():
    a, b = item(1), item(3)
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=0)
    q.try_append(a)
    q.try_append(b)
    assert q.prefix_end_at_or_before(AppendOrder(0, 1)) is None
    assert q.prefix_end_at_or_before(AppendOrder(1, 1)) == a.candidate.order
    assert q.prefix_end_at_or_before(AppendOrder(2, 1)) == a.candidate.order
    assert q.prefix_end_at_or_before(AppendOrder(3, 1)) == b.candidate.order
    assert q.prefix_end_at_or_before(AppendOrder(4, 1)) == b.candidate.order


@given(
    st.lists(
        st.tuples(st.sampled_from(["state", "event"]), st.sampled_from("abc")),
        min_size=1,
        max_size=35,
    )
)
@settings(max_examples=60, deadline=None)
def test_generated_overflow_and_worker_completions_preserve_accounting(sequence):
    q = queue(RESERVE + 3000)
    accepted = {}
    declared = set()
    written = set()
    active = None
    for n, (kind, key) in enumerate(sequence, 1):
        new = item(n, kind=kind, key=key)
        accepted[new.candidate.order] = new
        outcome = q.admit(new)
        declared.update(outcome.discarded)
        if not outcome.retained:
            assert new.candidate.order in declared
        assert q.accounted_bytes <= q.capacity_bytes
        assert q.queued_bytes <= q.accounted_bytes
        assert not (set(q.pending_orders) & declared)
        if active is not None:
            detached = (
                sum(
                    i.byte_size
                    for i in active.lease.items
                    if i.candidate.order not in q.pending_orders
                )
                if active.lease
                else 0
            )
            assert q.detached_in_flight_bytes == detached
        if n % 3 == 0 and active is None:
            active = q.lease_through(new.candidate.order)
        elif n % 3 == 1 and active is not None:
            if n % 2:
                q.retry(active)
            else:
                if active.lease is not None:
                    written.update(
                        i.candidate.order
                        for i in active.lease.items
                        if i.candidate.order in q.pending_orders
                    )
                q.acknowledge(active)
            active = None
            assert q.detached_in_flight_bytes == 0
        assert set(accepted) == set(q.pending_orders) | declared | written
        payload = sum(accepted[o].byte_size for o in q.pending_orders)
        marker_bytes = sum(len(m.projection().canonical_bytes) for m in q.stream_losses)
        assert q.accounted_bytes == payload + marker_bytes + RESERVE
        if q.global_loss is not None:
            assert q.stream_losses == ()


@pytest.mark.parametrize("invalid,error", [(AppendOrder(1, 1), KeyError)])
def test_prefix_on_never_populated_queue_rejects(invalid, error):
    q = queue()
    with pytest.raises(error):
        q.lease_through(invalid)


def test_future_prefix_and_wrong_instants_reject_without_mutating_queue():
    q = queue()
    a = item(2)
    q.admit(a)
    with pytest.raises(ValueError):
        q.lease_through(AppendOrder(3, 1))
    with pytest.raises(ValueError):
        q.admit(item(1))
    assert q.pending_orders == orders(2)
    assert q.lease_through(AppendOrder(2, 1)).lease.items == (a,)


@pytest.mark.parametrize(
    "invalid,error",
    [
        ("stale", RuntimeError),
        ("duplicate", ValueError),
        ("reversed", ValueError),
        ("unknown", KeyError),
        ("over_budget", ValueError),
        ("negative_reserve", ValueError),
        ("old_incoming", ValueError),
    ],
)
def test_internal_retention_rejects_invalid_plan_before_any_mutation(invalid, error):
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    a, b, c = item(1), item(2), item(3)
    q.try_append(a)
    q.try_append(b)
    view = q.snapshot()
    retained = (a.candidate.order, b.candidate.order, c.candidate.order)
    reserve = RESERVE
    if invalid == "stale":
        q.publish_capacity(100_000)
    elif invalid == "mutable":
        retained = list(retained)
    elif invalid == "wrong_order_type":
        retained = (None,)
    elif invalid == "duplicate":
        retained = (a.candidate.order, a.candidate.order)
    elif invalid == "reversed":
        retained = tuple(reversed(retained))
    elif invalid == "unknown":
        retained = (AppendOrder(4, 1),)
    elif invalid == "over_budget":
        reserve = 100_000
    elif invalid == "bad_reserve_type":
        reserve = True
    elif invalid == "negative_reserve":
        reserve = -1
    elif invalid == "old_incoming":
        c = a
    else:
        c = None
    before = q.snapshot()
    with pytest.raises(error):
        q._retain_after_overflow(view, c, retained, reserved_bytes=reserve)
    q.require_snapshot(before)
    assert q.pending_orders == orders(1, 2)
    assert q.queued_bytes == a.byte_size + b.byte_size


def test_internal_application_rotates_snapshot_and_consumes_discarded_high_water():
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    a, b = item(1), item(2)
    q.try_append(a)
    view = q.snapshot()
    q._retain_after_overflow(view, b, (a.candidate.order,), reserved_bytes=RESERVE)
    with pytest.raises(RuntimeError):
        q.require_snapshot(view)
    with pytest.raises(ValueError):
        q.try_append(b)
    assert q.snapshot().last_accepted == (b.candidate.order, b.fact.when)


@pytest.mark.parametrize("reserve,error", [(-1, ValueError)])
def test_internal_marker_reserve_rejects_invalid_values(reserve, error):
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    view = q.snapshot()
    with pytest.raises(error):
        q._set_metadata_reserve(reserve)
    q.require_snapshot(view)


def test_normal_admission_does_not_scan_pending_or_construct_markers(monkeypatch):
    q = queue()

    def forbidden(*args, **kwargs):
        raise AssertionError("Ordinary append scanned the pending queue or serialized a loss")

    monkeypatch.setattr(BoundedPendingFacts, "snapshot", forbidden)
    monkeypatch.setattr(StreamQueueLoss, "projection", forbidden)
    for n in range(1, 15):
        assert q.admit(item(n)).retained
    assert len(q.pending_orders) == 14


def test_marker_only_foreign_and_completed_attempts_are_rejected():
    first, second = queue(RESERVE), queue(RESERVE)
    first.admit(item(1))
    second.admit(item(1))
    own = first.lease_through(AppendOrder(1, 1))
    foreign = second.lease_through(AppendOrder(1, 1))
    for call in (first.retry, first.acknowledge):
        with pytest.raises(RuntimeError):
            call(foreign)
    first.acknowledge(own)
    for call in (first.retry, first.acknowledge):
        with pytest.raises(RuntimeError):
            call(own)
    second.retry(foreign)


def test_old_ack_keeps_grown_marker_reserve_for_next_admission():
    event, b, c = item(1, kind="event"), item(2, key="b"), item(3, key="c")
    q = queue(RESERVE + b.byte_size + c.byte_size + marker_size("event.a"))
    q.admit(event)
    q.admit(b)
    q.admit(c)
    old = q.lease_through(b.candidate.order)
    q.admit(item(4, kind="event"))
    q.acknowledge(old)
    newer = item(5, key="b")
    q.publish_capacity(RESERVE + c.byte_size + newer.byte_size + marker_size("event.a") - 1)
    q.admit(newer)
    assert q.accounted_bytes <= q.capacity_bytes
    assert q.global_loss is not None


@pytest.mark.parametrize("cycle", [-2, -1, 0, 1])
def test_retention_preserves_every_admitted_append_order_without_a_numeric_sentinel(cycle):
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=0)
    incoming = item(cycle)
    q._retain_after_overflow(q.snapshot(), incoming, (incoming.candidate.order,), reserved_bytes=0)
    assert q.pending_orders == (incoming.candidate.order,)


def test_repeated_reserve_changes_never_revive_a_prior_snapshot_and_zero_is_valid():
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    q._set_metadata_reserve(0)
    old = q.snapshot()
    assert old.reserved_bytes == 0
    q._set_metadata_reserve(1)
    q._set_metadata_reserve(0)
    with pytest.raises(RuntimeError):
        q.require_snapshot(old)
    assert q.snapshot().reserved_bytes == 0


def test_repeated_empty_retentions_never_revive_a_prior_snapshot():
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=0)
    q._retain_after_overflow(q.snapshot(), item(1), (), reserved_bytes=0)
    old = q.snapshot()
    q._retain_after_overflow(q.snapshot(), item(2), (), reserved_bytes=0)
    with pytest.raises(RuntimeError):
        q.require_snapshot(old)
    assert q.pending_orders == ()


def test_admission_outcome_is_frozen_and_slotted():
    result = queue().admit(item(1))
    assert not hasattr(result, "__dict__")
    with pytest.raises(FrozenInstanceError):
        result.retained = False


def test_same_instant_stream_loss_version_survives_older_marker_ack():
    event = item(1, kind="event")
    b, c = item(1, key="b", ordinal=2), item(1, key="c", ordinal=3)
    q = queue(RESERVE + b.byte_size + c.byte_size + marker_size("event.a"))
    q.admit(event)
    q.admit(b)
    q.admit(c)
    old = q.lease_through(b.candidate.order)
    marker = old.stream_losses[0]
    q.admit(item(1, kind="event", ordinal=4))
    assert q.stream_losses[0] == marker
    assert q.stream_losses[0] is not marker
    q.acknowledge(old)
    assert q.stream_losses[0] == marker
    assert q.lease_through(c.candidate.order).stream_losses == q.stream_losses
