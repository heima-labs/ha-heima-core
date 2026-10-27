"""L0 §4.6: admission priority, loss-metadata growth and global invalidation."""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.overflow_admission import (
    OverflowEntry,
    overflow_fact_entry,
    plan_overflow_admission,
)
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES as RESERVE,
)
from custom_components.heima.v3.runtime.queue_loss import (
    LossStreamBinding,
    StreamQueueLoss,
    open_global_loss,
)
from custom_components.heima.v3.runtime.retry_queue_policy import RetryEvictionCandidate
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")
ANCHOR = datetime(2026, 10, 16, tzinfo=UTC)


def at(second):
    return format_instant(ANCHOR + timedelta(seconds=second))


def fact(key="a", when=0):
    return build_house_fact(
        fact_type="signal." + key,
        value="on",
        where=Location("casa"),
        when=at(when),
        source=SOURCE,
        confidence=1,
    ).fact


def entry(n, kind="event", *, size=500, key="a", ref=None, start=None):
    state_key = fact_identity_key(fact(key)) if kind == "state" else None
    stream_ref = None if kind == "boundary" else (ref if ref is not None else kind + "." + key)
    return OverflowEntry(
        RetryEvictionCandidate(AppendOrder(n, 1), kind, state_key),
        at(n),
        size,
        stream_ref,
        at(n if start is None else start),
    )


def orders(*numbers):
    return tuple(AppendOrder(n, 1) for n in numbers)


def loss(ref, first, last=None):
    return StreamQueueLoss(ref, at(first), at(first if last is None else last))


@pytest.mark.parametrize("kind", ["state", "event"])
def test_fact_factory_matches_real_prepared_bytes_and_staged_binding(kind):
    original = fact()
    pending = prepare_pending_fact(original, AppendOrder(1, 1), kind)
    result = overflow_fact_entry(
        LossStreamBinding("ref", kind, original.fact_type, original.where), pending
    )
    assert result.byte_size == len(pending.encoded)
    assert result.candidate is pending.candidate
    assert result.stream_ref == "ref"
    assert result.when == result.loss_start == original.when
    assert not hasattr(result, "fact")


def test_ordered_distinct_instants_within_one_cycle_remain_valid_overflow_entries():
    first = entry(1)
    later = replace(
        entry(1),
        candidate=RetryEvictionCandidate(AppendOrder(1, 2), "event", None),
        when=at(1.5),
        loss_start=at(1.5),
    )
    result = plan_overflow_admission((first,), later, capacity_bytes=RESERVE + 2000)
    assert result.retained == (AppendOrder(1, 1), AppendOrder(1, 2))
    assert result.discarded == ()


def test_regressed_instant_within_one_cycle_rejects_overflow_snapshot():
    first = replace(entry(1), when=at(1.5), loss_start=at(1.5))
    earlier = replace(entry(1), candidate=RetryEvictionCandidate(AppendOrder(1, 2), "event", None))
    with pytest.raises(ValueError, match="instant"):
        plan_overflow_admission((first,), earlier, capacity_bytes=RESERVE + 2000)


@pytest.mark.parametrize("offset,discard", [(-1, True), (0, False), (1, False)])
def test_capacity_boundary_includes_existing_loss_and_reserve_once(offset, discard):
    existing = loss("old", 0)
    size = len(existing.projection().canonical_bytes)
    incoming = entry(1)
    result = plan_overflow_admission(
        (), incoming, capacity_bytes=RESERVE + size + 500 + offset, stream_losses=(existing,)
    )
    assert bool(result.discarded) is discard
    assert result.accounted_bytes <= RESERVE + size + 500 + offset
    if not discard:
        assert result.retained == orders(1)
        assert result.stream_losses == (existing,)
        assert result.queued_bytes == 500 + size


def test_superseded_states_are_dropped_before_older_events_and_latest_remains():
    pending = (entry(1, "event"), entry(2, "state"))
    incoming = entry(3, "state")
    marker_size = len(loss("state.a", 2).projection().canonical_bytes)
    result = plan_overflow_admission(pending, incoming, capacity_bytes=RESERVE + 1000 + marker_size)
    assert result.retained == orders(1, 3)
    assert result.discarded == orders(2)
    assert result.stream_losses == (loss("state.a", 2),)
    assert result.global_loss is None
    assert pending[1].candidate.order == AppendOrder(2, 1)


def test_event_discard_is_global_fifo_and_never_payload_deduplication():
    result = plan_overflow_admission(
        (entry(1), entry(2, key="b")), entry(3), capacity_bytes=RESERVE + 1200
    )
    assert result.retained == orders(2, 3)
    assert result.discarded == orders(1)
    assert result.global_loss is None
    assert result.stream_losses == (loss("event.a", 1),)


def test_multiple_discarded_states_merge_one_stream_extent_without_extra_markers():
    result = plan_overflow_admission(
        (entry(1, "state"), entry(2, "state")), entry(3, "state"), capacity_bytes=RESERVE + 800
    )
    assert result.retained == orders(3)
    assert result.discarded == orders(1, 2)
    assert result.stream_losses == (loss("state.a", 1, 2),)
    assert result.global_loss is None


def test_marker_growth_can_require_global_without_dropping_a_latest_state():
    long_ref = "x" * 2000
    result = plan_overflow_admission(
        (entry(1, "state", ref=long_ref),),
        entry(2, "state", ref=long_ref),
        capacity_bytes=RESERVE + 700,
    )
    assert result.retained == orders(2)
    assert result.discarded == orders(1)
    assert result.stream_losses == ()
    assert result.global_loss.first_lost_at == at(1)
    assert result.global_loss.invalidation_order == AppendOrder(2, 1)
    assert result.payload_bytes == 500
    assert result.accounted_bytes == RESERVE + 500
    assert result.queued_bytes == 500 + len(result.global_loss.projection().canonical_bytes)


def test_protected_latest_and_boundaries_drop_in_oldest_order_and_use_earlier_loss_start():
    pending = (entry(1, "boundary", start=-10), entry(2, "state", key="b"))
    incoming = entry(3, "state", key="c")
    result = plan_overflow_admission(pending, incoming, capacity_bytes=RESERVE + 1000)
    assert result.retained == orders(2, 3)
    assert result.discarded == orders(1)
    assert result.global_loss.first_lost_at == at(-10)
    assert result.global_loss.invalidated_at == at(3)
    assert result.global_loss.invalidation_order == AppendOrder(3, 1)


def test_global_replacement_preserves_old_stream_loss_start_and_keeps_remaining_boundaries():
    old = loss("old", -5, -4)
    result = plan_overflow_admission(
        (entry(1, "state"),),
        entry(2, "boundary"),
        capacity_bytes=RESERVE + 1000,
        stream_losses=(old, loss("ancient", -10, -9)),
    )
    assert result.retained == orders(1, 2)
    assert result.discarded == ()
    assert result.stream_losses == ()
    assert result.global_loss.first_lost_at == at(-10)
    assert result.global_loss.invalidation_order == AppendOrder(2, 1)


@pytest.mark.parametrize(
    "kind,global_expected", [("event", False), ("state", True), ("boundary", True)]
)
def test_oversized_incoming_drops_immediately_without_evicting_fitting_older_work(
    kind, global_expected
):
    incoming = entry(2, kind, size=2000)
    result = plan_overflow_admission(
        (entry(1, "state", key="b"),), incoming, capacity_bytes=RESERVE + 1000
    )
    assert result.retained == orders(1)
    assert result.discarded == orders(2)
    assert (result.global_loss is not None) is global_expected
    if global_expected:
        assert result.global_loss.invalidation_order == AppendOrder(2, 1)
    else:
        assert result.stream_losses == (loss("event.a", 2),)


def test_only_global_reserve_capacity_still_reports_all_loss_and_fits():
    result = plan_overflow_admission(
        (entry(1, "state"),), entry(2, "event"), capacity_bytes=RESERVE
    )
    assert result.retained == ()
    assert result.discarded == orders(2, 1)  # oversized incoming handled first
    assert result.accounted_bytes == RESERVE
    assert result.queued_bytes <= RESERVE
    assert result.global_loss.first_lost_at == at(1)


def test_global_epoch_ordinary_loss_extends_without_invalidating_again():
    previous = open_global_loss(at(-5), at(-4), at(0), AppendOrder(0, 1))
    result = plan_overflow_admission(
        (entry(1, "state"),), entry(2, "state"), capacity_bytes=RESERVE + 700, global_loss=previous
    )
    assert result.discarded == orders(1)
    assert result.global_loss.last_lost_at == at(1)
    assert result.global_loss.invalidation_order == AppendOrder(0, 1)
    assert result.global_loss.invalidated_at == at(0)


def test_global_epoch_protected_loss_advances_invalidation_and_preserves_earliest_history():
    previous = open_global_loss(at(-5), at(-4), at(0), AppendOrder(0, 1))
    result = plan_overflow_admission(
        (entry(1, "state", key="a"),),
        entry(2, "state", key="b"),
        capacity_bytes=RESERVE + 500,
        global_loss=previous,
    )
    assert result.retained == orders(2)
    assert result.discarded == orders(1)
    assert result.global_loss.first_lost_at == at(-5)
    assert result.global_loss.invalidation_order == AppendOrder(2, 1)


@pytest.mark.parametrize(
    "streams,global_marker,error",
    [
        ((), None, None),
        ((loss("s", 0),), None, None),
        ((), open_global_loss(at(0), at(0), at(0), AppendOrder(0, 1)), None),
        ((loss("s", 0),), open_global_loss(at(0), at(0), at(0), AppendOrder(0, 1)), ValueError),
        ([], None, TypeError),
        ((None,), None, TypeError),
        ((), "bad", TypeError),
        ((loss("s", 0), loss("s", 0)), None, ValueError),
    ],
)
def test_stream_and_global_snapshot_decision_table_mcdc(streams, global_marker, error):
    args = dict(capacity_bytes=RESERVE + 5000, stream_losses=streams, global_loss=global_marker)
    if error:
        with pytest.raises(error):
            plan_overflow_admission((), entry(1), **args)
    else:
        result = plan_overflow_admission((), entry(1), **args)
        assert result.discarded == ()
        assert result.global_loss == global_marker


@pytest.mark.parametrize(
    "changes,error",
    [
        ({"candidate": None}, TypeError),
        ({"byte_size": True}, TypeError),
        ({"byte_size": 0}, ValueError),
        ({"byte_size": -1}, ValueError),
        ({"stream_ref": None}, TypeError),
        ({"stream_ref": ""}, ValueError),
        ({"loss_start": at(2)}, ValueError),
        ({"loss_start": at(0)}, ValueError),
    ],
)
def test_entry_validation_rejects_invalid_metadata(changes, error):
    with pytest.raises(error):
        replace(entry(1), **changes)


def test_boundary_cannot_claim_a_fact_stream_reference():
    with pytest.raises(ValueError):
        replace(entry(1, "boundary"), stream_ref="s")


@pytest.mark.parametrize(
    "pending,incoming,error",
    [
        ([], entry(2), TypeError),
        ((None,), entry(2), TypeError),
        ((), None, TypeError),
        ((entry(2),), entry(1), ValueError),
        ((entry(1),), entry(1), ValueError),
        (
            (entry(1),),
            replace(
                entry(1),
                candidate=RetryEvictionCandidate(AppendOrder(1, 2), "event"),
                when=at(0),
                loss_start=at(0),
            ),
            ValueError,
        ),
        ((entry(1),), replace(entry(2), when=at(1), loss_start=at(1)), ValueError),
    ],
)
def test_snapshot_order_and_cycle_time_validation(pending, incoming, error):
    with pytest.raises(error):
        plan_overflow_admission(pending, incoming, capacity_bytes=RESERVE + 5000)


def test_capacity_future_loss_and_future_invalidation_inputs_are_rejected():
    for cap in (True, RESERVE - 1):
        with pytest.raises((TypeError, ValueError)):
            plan_overflow_admission((), entry(1), capacity_bytes=cap)
    with pytest.raises(ValueError):
        plan_overflow_admission(
            (), entry(1), capacity_bytes=RESERVE + 5000, stream_losses=(loss("s", 2),)
        )
    previous = open_global_loss(at(2), at(2), at(3), AppendOrder(3, 1))
    with pytest.raises(ValueError):
        plan_overflow_admission((), entry(1), capacity_bytes=RESERVE + 5000, global_loss=previous)


def test_results_and_entries_are_frozen_slotted_and_have_no_payload_journal():
    incoming = entry(1)
    result = plan_overflow_admission((), incoming, capacity_bytes=RESERVE + 500)
    for record, field, value in ((incoming, "byte_size", 0), (result, "retained", ())):
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, value)
        assert not hasattr(record, "__dict__")
    assert result.retained == orders(1)
    assert not hasattr(result, "facts")


@settings(deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["state", "event", "boundary"]),
            st.sampled_from(["a", "b", "c"]),
            st.integers(1, 1500),
        ),
        min_size=1,
        max_size=20,
    ),
    st.integers(0, 6000),
)
def test_generated_plan_is_bounded_partitions_every_order_and_never_loses_without_metadata(
    specs, usable
):
    entries = tuple(
        entry(i, kind, key=key, size=size) for i, (kind, key, size) in enumerate(specs, 1)
    )
    result = plan_overflow_admission(entries[:-1], entries[-1], capacity_bytes=RESERVE + usable)
    assert set(result.retained).isdisjoint(result.discarded)
    assert set(result.retained) | set(result.discarded) == {
        item.candidate.order for item in entries
    }
    assert len(result.retained) + len(result.discarded) == len(entries)
    assert result.retained == tuple(sorted(result.retained, key=lambda order: order.cycle_id))
    assert result.payload_bytes == sum(
        item.byte_size for item in entries if item.candidate.order in result.retained
    )
    assert result.accounted_bytes <= RESERVE + usable
    assert result.queued_bytes <= result.accounted_bytes
    if result.global_loss is not None:
        assert result.stream_losses == ()
        assert result.global_loss.invalidation_order == entries[-1].candidate.order
        assert result.global_loss.first_lost_at == min(
            item.loss_start for item in entries if item.candidate.order in result.discarded
        )
        assert result.global_loss.last_lost_at == max(
            item.when for item in entries if item.candidate.order in result.discarded
        )
    else:
        markers = {marker.stream_ref: marker for marker in result.stream_losses}
        for item in entries:
            if item.candidate.kind == "state":
                latest = max(
                    other.candidate.order.cycle_id
                    for other in entries
                    if other.candidate.kind == "state"
                    and other.candidate.state_key == item.candidate.state_key
                )
                if item.candidate.order.cycle_id == latest:
                    assert item.candidate.order in result.retained
            if item.candidate.kind == "boundary":
                assert item.candidate.order in result.retained
            if item.candidate.order in result.discarded:
                assert item.stream_ref in markers
                assert (
                    markers[item.stream_ref].first_lost_at
                    <= item.when
                    <= markers[item.stream_ref].last_lost_at
                )


def test_future_invalidation_is_rejected_even_when_its_lost_records_are_old():
    previous = open_global_loss(at(-2), at(-1), at(3), AppendOrder(3, 1))
    with pytest.raises(ValueError):
        plan_overflow_admission((), entry(1), capacity_bytes=RESERVE + 5000, global_loss=previous)


def test_existing_marker_bytes_are_summed_across_streams():
    markers = (loss("a", -2), loss("b", -1))
    result = plan_overflow_admission(
        (), entry(1), capacity_bytes=RESERVE + 5000, stream_losses=markers
    )
    assert result.stream_loss_bytes == sum(len(m.projection().canonical_bytes) for m in markers)
    assert result.retained == orders(1)


def test_new_loss_adds_to_other_stream_marker_bytes():
    existing = loss("other", -1)
    result = plan_overflow_admission(
        (entry(1, size=2000),),
        entry(2, size=1000),
        capacity_bytes=RESERVE + 1500,
        stream_losses=(existing,),
    )
    assert result.discarded == orders(1)
    assert result.global_loss is None
    assert len(result.stream_losses) == 2
    assert result.stream_loss_bytes == sum(
        len(m.projection().canonical_bytes) for m in result.stream_losses
    )


@pytest.mark.parametrize("global_epoch", [False, True])
def test_loss_at_incoming_cycle_is_not_a_future_loss(global_epoch):
    incoming = replace(entry(1), candidate=RetryEvictionCandidate(AppendOrder(1, 2), "event"))
    marker = loss("earlier_ordinal", 1)
    epoch = open_global_loss(at(1), at(1), at(1), AppendOrder(1, 1))
    result = plan_overflow_admission(
        (),
        incoming,
        capacity_bytes=RESERVE + 5000,
        stream_losses=() if global_epoch else (marker,),
        global_loss=epoch if global_epoch else None,
    )
    assert result.retained == (AppendOrder(1, 2),)
    assert result.global_loss == (epoch if global_epoch else None)
    assert result.stream_losses == (() if global_epoch else (marker,))
