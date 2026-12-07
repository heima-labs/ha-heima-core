"""A2 owner must settle original fact and loss obligations with its queue lease."""

import sqlite3
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import (
    PreparedStateProducerGeneration,
)
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.overflow_cycle_owner import OverflowCycleOwner
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    baseline_seed_current,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import (
    QueueAttemptBatchWrite,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

WHEN = EvidenceInstant("2026-10-19T10:00:00.000000+00:00")
DONE = EvidenceInstant("2026-10-19T10:00:00.000001+00:00")
WHERE = Location("casa")
BINDINGS = (LossStreamBinding("state.signal", "state", "signal", WHERE),)
MARKER_BYTES = len(CycleCommitMarker(1, DONE).projection().canonical_bytes)


def _cycle():
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    cycle = coordinator.begin_cycle(WHEN, "origin")
    return coordinator, cycle


def _item(coordinator, cycle, value, *, when=WHEN):
    fact = build_house_fact(
        fact_type="signal",
        value=value,
        where=WHERE,
        when=when,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, coordinator.allocate_order(cycle), "state")


@pytest.mark.asyncio
async def test_seal_accepts_earlier_fact_in_same_cycle_and_rejects_later_fact(tmp_path):
    early = EvidenceInstant("2026-10-19T09:59:59.999999+00:00")
    late = DONE
    for when, valid in ((early, True), (late, False)):
        coordinator, cycle = _cycle()
        owner, _, _, host = _owner(
            tmp_path / f"instant-{valid}.sqlite3", GLOBAL_LOSS_RESERVE_BYTES + 20_000
        )
        try:
            owner.admit_prepared(_item(coordinator, cycle, "value", when=when))
            coordinator.capture_input_barrier(cycle)
            completed = coordinator.complete_cycle(cycle)
            if valid:
                owner.seal(completed, completed_at=DONE)
            else:
                with pytest.raises(ValueError, match="instant"):
                    owner.seal(completed, completed_at=DONE)
        finally:
            await host.aclose()


def _owner(path, capacity, *, epoch_id=None, bindings=BINDINGS):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_retention_marker_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)
    queue = FactRetryQueue(bindings, capacity_bytes=capacity)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    return (
        OverflowCycleOwner(queue, inventory, host, bindings, run_id="run", epoch_id=epoch_id),
        queue,
        inventory,
        host,
    )


@pytest.mark.asyncio
async def test_unowned_discard_cannot_be_accounted_or_persisted(tmp_path):
    path = tmp_path / "unowned-discard.sqlite3"
    owner, _queue, inventory, host = _owner(path, GLOBAL_LOSS_RESERVE_BYTES)
    try:
        with pytest.raises(RuntimeError, match="unowned append position"):
            owner._apply_discarded((AppendOrder(1, 1),))
        assert inventory.through_sequence == 0
        assert host.active is None
        with sqlite3.connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_global_overflow_baseline_seed_settles_with_exact_fact_receipt(tmp_path):
    path = tmp_path / "baseline-owner.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "L" * 8000)
    seed_item = _item(coordinator, cycle, "fresh")
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + seed_item.byte_size + MARKER_BYTES,
        epoch_id="epoch-1",
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            assert queue.global_loss is not None
            owner.admit_prepared(seed_item)
            assert queue.pending_orders == (seed_item.candidate.order,)
            seed = BaselineSeedWrite("epoch-1", queue.global_loss, "run", seed_item)
            owner.register_seed(seed)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert baseline_seed_current(connection, fact_identity_key(seed_item.fact))
                assert connection.execute(
                    "SELECT count(*) FROM state_baseline_seeds_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_long_outage_collapses_discarded_owner_records_and_loss_obligations(
    tmp_path,
):
    path = tmp_path / "bounded-owner.sqlite3"
    coordinator, cycle = _cycle()
    first = _item(coordinator, cycle, "v")
    marker_bytes = len(StreamQueueLoss("state.signal", WHEN, WHEN).projection().canonical_bytes)
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + first.byte_size + marker_bytes,
        epoch_id="epoch-1",
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(first)
            for _ in range(999):
                owner.admit_prepared(_item(coordinator, cycle, "v"))
            assert len(queue.pending_orders) == 1
            assert len(owner._facts) == 1
            assert len(owner._loss_items) <= 2
            assert len(inventory._items) <= 3
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            assert len(inventory._items) <= 4
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            assert inventory.ranges()[0].outcome != "accounted"
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (1,)
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_discarded_baseline_seed_does_not_recover_key(tmp_path):
    path = tmp_path / "discarded-baseline.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "L" * 8000)
    seed_item = _item(coordinator, cycle, "fresh")
    newer = _item(coordinator, cycle, "newer")
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + seed_item.byte_size + MARKER_BYTES,
        epoch_id="epoch-1",
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            owner.admit_prepared(seed_item)
            assert queue.global_loss is not None
            owner.register_seed(BaselineSeedWrite("epoch-1", queue.global_loss, "run", seed_item))
            owner.admit_prepared(newer)
            assert seed_item.candidate.order not in queue.pending_orders
            assert not owner._seeds
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert not baseline_seed_current(connection, fact_identity_key(seed_item.fact))
                assert connection.execute(
                    "SELECT count(*) FROM state_baseline_seeds_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_discarded_stream_interval_persists_both_loss_bounds(tmp_path):
    path = tmp_path / "stream-interval.sqlite3"
    coordinator, cycle = _cycle()
    earliest = EvidenceInstant("2026-10-19T09:59:58.000000+00:00")
    middle = EvidenceInstant("2026-10-19T09:59:59.000000+00:00")
    first = _item(coordinator, cycle, "a", when=earliest)
    second = _item(coordinator, cycle, "b", when=middle)
    retained = _item(coordinator, cycle, "c")
    stream_bytes = len(
        StreamQueueLoss("state.signal", earliest, middle).projection().canonical_bytes
    )
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + retained.byte_size + stream_bytes + MARKER_BYTES,
    )
    try:
        async with host.exclusive():
            for item in (first, second, retained):
                owner.admit_prepared(item)
            assert queue.pending_orders == (retained.candidate.order,)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT stream_ref, first_lost_at, last_lost_at FROM stream_queue_losses_v1"
                ).fetchall() == [("state.signal", earliest, middle)]
                assert connection.execute("SELECT ordinal FROM cycle_facts_v1").fetchall() == [(3,)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong_end", ("first", "last"))
async def test_incomplete_loss_marker_cannot_commit_discarded_interval(
    tmp_path, monkeypatch, wrong_end
):
    path = tmp_path / f"incomplete-loss-{wrong_end}.sqlite3"
    coordinator, cycle = _cycle()
    earliest = EvidenceInstant("2026-10-19T09:59:58.000000+00:00")
    middle = EvidenceInstant("2026-10-19T09:59:59.000000+00:00")
    first = _item(coordinator, cycle, "a", when=earliest)
    second = _item(coordinator, cycle, "b", when=middle)
    retained = _item(coordinator, cycle, "c")
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES
        + retained.byte_size
        + len(StreamQueueLoss("state.signal", earliest, middle).projection().canonical_bytes)
        + MARKER_BYTES,
    )
    try:
        async with host.exclusive():
            for item in (first, second, retained):
                owner.admit_prepared(item)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            original_lease = queue.lease_through

            def incomplete_lease(end):
                attempt = original_lease(end)
                wrong = (
                    StreamQueueLoss("state.signal", middle, middle)
                    if wrong_end == "first"
                    else StreamQueueLoss("state.signal", earliest, earliest)
                )
                object.__setattr__(attempt, "stream_losses", (wrong,))
                return attempt

            monkeypatch.setattr(queue, "lease_through", incomplete_lease)
            with pytest.raises(RuntimeError, match="durable loss marker"):
                owner.dispatch_backlog((owner,))
            assert host.active is None
            assert inventory.ranges()[0].outcome == "pending"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_coverage_tracks_every_discarded_instant_before_durable_dispatch(
    tmp_path,
):
    path = tmp_path / "coverage-range.sqlite3"
    coordinator, cycle = _cycle()
    earliest = EvidenceInstant("2026-10-19T09:59:57.000000+00:00")
    middle = EvidenceInstant("2026-10-19T09:59:58.000000+00:00")
    latest = EvidenceInstant("2026-10-19T09:59:59.000000+00:00")
    discarded = (
        _item(coordinator, cycle, "a", when=earliest),
        _item(coordinator, cycle, "b", when=middle),
        _item(coordinator, cycle, "c", when=latest),
    )
    retained = _item(coordinator, cycle, "d")
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES
        + retained.byte_size
        + len(StreamQueueLoss("state.signal", earliest, latest).projection().canonical_bytes)
        + MARKER_BYTES,
    )
    try:
        async with host.exclusive():
            for item in (*discarded, retained):
                owner.admit_prepared(item)
            assert queue.pending_orders == (retained.candidate.order,)
            assert owner._lost_by_stream["state.signal"] == (earliest, latest)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT first_lost_at, last_lost_at FROM stream_queue_losses_v1"
                ).fetchall() == [(earliest, latest)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_new_global_invalidation_discards_old_pending_seed(tmp_path):
    path = tmp_path / "new-invalidation.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "L" * 8000)
    seed_item = _item(coordinator, cycle, "fresh")
    owner, queue, _inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + seed_item.byte_size + MARKER_BYTES,
        epoch_id="epoch-1",
    )
    try:
        owner.admit_prepared(lost)
        owner.admit_prepared(seed_item)
        old_loss = queue.global_loss
        assert old_loss is not None
        owner.register_seed(BaselineSeedWrite("epoch-1", old_loss, "run", seed_item))
        assert owner._seeds
        new_loss = GlobalQueueLoss(
            old_loss.first_lost_at,
            old_loss.last_lost_at,
            old_loss.invalidated_at,
            old_loss.invalidation_order,
        )
        object.__setattr__(queue, "_global", new_loss)
        owner._apply_discarded(())
        assert not owner._seeds
        with pytest.raises(ValueError, match="invalidation"):
            owner.register_seed(BaselineSeedWrite("epoch-1", old_loss, "run", seed_item))
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_baseline_seed_requires_original_retained_reference(tmp_path):
    path = tmp_path / "foreign-baseline.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "L" * 8000)
    seed_item = _item(coordinator, cycle, "fresh")
    owner, queue, inventory, host = _owner(
        path, GLOBAL_LOSS_RESERVE_BYTES + seed_item.byte_size, epoch_id="epoch-1"
    )
    try:
        owner.admit_prepared(lost)
        owner.admit_prepared(seed_item)
        assert queue.global_loss is not None
        copy = prepare_pending_fact(seed_item.fact, seed_item.candidate.order, "state")
        assert copy == seed_item and copy is not seed_item
        with pytest.raises(ValueError, match="retained original fact"):
            owner.register_seed(BaselineSeedWrite("epoch-1", queue.global_loss, "run", copy))
        assert inventory.through_sequence == 4
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_baseline_seed_rejects_foreign_namespace_and_sealed_cycle(tmp_path):
    path = tmp_path / "seed-authority.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "L" * 8000)
    retained = _item(coordinator, cycle, "fresh")
    owner, queue, _inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + retained.byte_size + MARKER_BYTES,
        epoch_id="epoch-1",
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            owner.admit_prepared(retained)
            loss = queue.global_loss
            assert loss is not None
            with pytest.raises(ValueError, match="namespace"):
                owner.register_seed(BaselineSeedWrite("epoch-1", loss, "foreign", retained))
            with pytest.raises(ValueError, match="namespace"):
                owner.register_seed(BaselineSeedWrite("foreign", loss, "run", retained))
            assert not owner._seeds
            owner.register_seed(BaselineSeedWrite("epoch-1", loss, "run", retained))
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            with pytest.raises(RuntimeError, match="sealed"):
                owner.register_seed(BaselineSeedWrite("epoch-1", loss, "run", retained))
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert baseline_seed_current(connection, fact_identity_key(retained.fact))
                assert connection.execute(
                    "SELECT count(*) FROM state_baseline_seeds_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12)
@given(st.integers(min_value=1, max_value=30))
async def test_generated_retained_baseline_seeds_are_durable_after_receipt(length):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "generated-baseline.sqlite3"
        coordinator, cycle = _cycle()
        lost = _item(coordinator, cycle, "L" * 8000)
        seed_item = _item(coordinator, cycle, "S" * length)
        owner, queue, inventory, host = _owner(
            path,
            GLOBAL_LOSS_RESERVE_BYTES + seed_item.byte_size + MARKER_BYTES,
            epoch_id="epoch-1",
        )
        try:
            async with host.exclusive():
                owner.admit_prepared(lost)
                owner.admit_prepared(seed_item)
                assert queue.global_loss is not None
                owner.register_seed(
                    BaselineSeedWrite("epoch-1", queue.global_loss, "run", seed_item)
                )
                coordinator.capture_input_barrier(cycle)
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
                attempt, queue_attempt = owner.dispatch_backlog((owner,))
                owner.settle_backlog((owner,), attempt, queue_attempt, await host.wait(attempt))
                with sqlite3.connect(path) as connection:
                    connection.execute("BEGIN")
                    assert baseline_seed_current(connection, fact_identity_key(seed_item.fact))
                assert inventory.ranges()[0].outcome == "accounted"
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_inline_audit_event_is_accounted_with_loss_and_cycle_commit(tmp_path):
    path = tmp_path / "audit-event.sqlite3"
    coordinator, cycle = _cycle()
    audit_fact = build_house_fact(
        fact_type="audit.sample",
        value="transition",
        where=WHERE,
        when=WHEN,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    audit = prepare_pending_fact(audit_fact, coordinator.allocate_order(cycle), "event")
    state = _item(coordinator, cycle, "state")
    audit_binding = LossStreamBinding("audit.sample", "event", "audit.sample", WHERE)
    marker_size = len(StreamQueueLoss("audit.sample", WHEN, WHEN).projection().canonical_bytes)
    owner, queue, inventory, host = _owner(
        path,
        GLOBAL_LOSS_RESERVE_BYTES + state.byte_size + marker_size + MARKER_BYTES,
        bindings=(*BINDINGS, audit_binding),
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(audit, accounting_kind="audit")
            assert inventory._items[1].kind == "audit"
            owner.admit_prepared(state)
            assert queue.pending_orders == (state.candidate.order,)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            assert completion.value is not None
            assert completion.value.forgotten_through == 1
            assert [entry.item.kind for entry in completion.value.resolutions] == [
                "fact",
                "loss",
                "continuity",
            ]
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT ordinal FROM cycle_facts_v1").fetchall() == [(2,)]
                assert connection.execute(
                    "SELECT stream_ref FROM stream_queue_losses_v1"
                ).fetchall() == [("audit.sample",)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_audit_accounting_requires_an_event_fact(tmp_path):
    path = tmp_path / "audit-kind.sqlite3"
    coordinator, cycle = _cycle()
    state = _item(coordinator, cycle, "state")
    owner, _queue, _inventory, host = _owner(path, GLOBAL_LOSS_RESERVE_BYTES + state.byte_size)
    try:
        with pytest.raises(ValueError, match="event fact"):
            owner.admit_prepared(state, accounting_kind="audit")
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_overflow_resolves_original_fact_and_loss_only_after_matched_commit(
    tmp_path,
):
    path = tmp_path / "overflow.sqlite3"
    coordinator, cycle = _cycle()
    first = _item(coordinator, cycle, "first")
    second = _item(coordinator, cycle, "second")
    marker_size = len(StreamQueueLoss("state.signal", WHEN, WHEN).projection().canonical_bytes)
    owner, queue, inventory, host = _owner(
        path, GLOBAL_LOSS_RESERVE_BYTES + second.byte_size + marker_size + MARKER_BYTES
    )
    try:
        async with host.exclusive():
            owner.admit_prepared(first)
            owner.admit_prepared(second)
            assert queue.pending_orders == (second.candidate.order,)
            assert first.candidate.order not in owner._facts
            assert tuple(owner._facts) == (second.candidate.order,)
            assert inventory._items.get(1) is None
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            assert queue.pending_boundaries == (owner._prepared_marker,)
            assert [item.outcome for item in inventory.ranges()] == ["pending"]
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.error is None
            assert queue.pending_orders == (
                second.candidate.order,
                owner._prepared_marker.candidate.order,
            )
            assert inventory.ranges()[0].outcome == "pending"
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert queue.pending_orders == ()
            assert queue.stream_losses == ()
            assert inventory.through_sequence == 4
            assert inventory.ranges()[0].outcome == "accounted"
            inventory.freeze_orderly_drain(DONE)
            with pytest.raises(RuntimeError, match="declared loss"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT ordinal FROM cycle_facts_v1").fetchall() == [(2,)]
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1,)
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@given(st.integers(min_value=2, max_value=6))
@settings(max_examples=8, deadline=None)
async def test_every_discarded_original_ordinal_is_settled_once(count):
    with TemporaryDirectory(prefix="heima-a2-overflow-owner-") as directory:
        path = Path(directory) / "overflow.sqlite3"
        coordinator, cycle = _cycle()
        items = tuple(_item(coordinator, cycle, f"value-{index}") for index in range(count))
        marker_size = len(StreamQueueLoss("state.signal", WHEN, WHEN).projection().canonical_bytes)
        owner, queue, inventory, host = _owner(
            path,
            GLOBAL_LOSS_RESERVE_BYTES + items[-1].byte_size + marker_size + MARKER_BYTES,
        )
        try:
            async with host.exclusive():
                for item in items:
                    owner.admit_prepared(item)
                assert queue.pending_orders == (items[-1].candidate.order,)
                coordinator.capture_input_barrier(cycle)
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
                attempt, queue_attempt = owner.dispatch_backlog((owner,))
                completion = await host.wait(attempt)
                assert completion.error is None
                owner.settle_backlog((owner,), attempt, queue_attempt, completion)
                assert inventory.through_sequence == count + 2
                assert inventory.ranges()[0].outcome == "accounted"
                with sqlite3.connect(path) as connection:
                    assert connection.execute("SELECT ordinal FROM cycle_facts_v1").fetchall() == [
                        (count,)
                    ]
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_global_overflow_declaration_resolves_marker_only_cycle(tmp_path):
    path = tmp_path / "global.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "lost")
    owner, queue, inventory, host = _owner(path, GLOBAL_LOSS_RESERVE_BYTES, epoch_id="epoch-1")
    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            assert queue.pending_orders == ()
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            assert queue.pending_boundaries == ()
            assert queue.global_loss is not None
            assert queue.global_loss.last_lost_at == DONE
            attempt, queue_attempt = owner.dispatch_backlog((owner,))
            completion = await host.wait(attempt)
            assert completion.value is not None
            assert completion.value.resolutions[-1].outcome == "loss_declared"
            owner.settle_backlog((owner,), attempt, queue_attempt, completion)
            assert completion.error is None
            assert queue.global_loss is not None
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (0,)
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_independent_audit_obligation_refuses_partial_cycle_settlement(tmp_path):
    path = tmp_path / "audit.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "lost")
    owner, queue, inventory, host = _owner(path, GLOBAL_LOSS_RESERVE_BYTES, epoch_id="epoch-1")
    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            inventory.register("audit")
            with pytest.raises(RuntimeError, match="Backlog has an independent pending obligation"):
                owner.dispatch_backlog((owner,))
            assert host.active is None
            assert queue.global_loss is not None
            assert inventory.ranges()[0].outcome == "pending"
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_precommit_failure_preserves_original_membership_for_exact_retry(
    tmp_path, monkeypatch
):
    path = tmp_path / "retry.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "lost")
    owner, queue, inventory, host = _owner(
        path, GLOBAL_LOSS_RESERVE_BYTES + MARKER_BYTES, epoch_id="epoch-1"
    )
    original = QueueAttemptBatchWrite.__call__
    calls = 0

    def fail_once(self, connection):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("before COMMIT")
        return original(self, connection)

    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_once)
            first, queue_attempt = owner.dispatch_backlog((owner,))
            failed = await host.wait(first)
            assert isinstance(failed.error, RuntimeError)
            owner.settle_backlog((owner,), first, queue_attempt, failed)
            assert inventory.ranges()[0].outcome == "pending"
            assert queue.global_loss is not None
            retry, queue_attempt = owner.dispatch_backlog((owner,), retry_failed=True)
            succeeded = await host.wait(retry)
            assert succeeded.error is None
            owner.settle_backlog((owner,), retry, queue_attempt, succeeded)
            assert calls == 2
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_committed_write_with_lost_receipt_settles_on_exact_replay(tmp_path, monkeypatch):
    path = tmp_path / "lost-receipt.sqlite3"
    coordinator, cycle = _cycle()
    lost = _item(coordinator, cycle, "lost")
    owner, queue, inventory, host = _owner(
        path, GLOBAL_LOSS_RESERVE_BYTES + MARKER_BYTES, epoch_id="epoch-1"
    )
    original_run = SQLiteTransactionWriter.run
    calls = 0

    def lose_first_receipt(self, operation):
        nonlocal calls
        result = original_run(self, operation)
        calls += 1
        if calls == 1:
            self.close()
            raise RuntimeError("receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            owner.admit_prepared(lost)
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_first_receipt)
            first, queue_attempt = owner.dispatch_backlog((owner,))
            uncertain = await host.wait(first)
            assert isinstance(uncertain.error, RuntimeError)
            assert uncertain.outcome == "uncertain"
            owner.settle_backlog((owner,), first, queue_attempt, uncertain)
            assert inventory.ranges()[0].outcome == "pending"
            assert queue.global_loss is not None
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (1,)
            retry, queue_attempt = owner.dispatch_backlog((owner,), retry_failed=True)
            exact = await host.wait(retry)
            assert exact.error is None
            assert exact.outcome is None  # exact SQL replay changed no durable row
            owner.settle_backlog((owner,), retry, queue_attempt, exact)
            assert calls == 2
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        await host.aclose()
