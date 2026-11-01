"""Fact-only cycle owner through queue, accounting and a real SQLite worker."""

import sqlite3
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.loss_free_cycle_owner import LossFreeCycleOwner
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

WHEN = EvidenceInstant("2026-10-19T10:00:00.000000+00:00")
DONE = EvidenceInstant("2026-10-19T10:00:00.000001+00:00")
WHERE = Location("casa")
MARKER_BYTES = len(CycleCommitMarker(1, DONE).projection().canonical_bytes)


def _store(path: Path) -> SQLiteWriterHost:
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
    return SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))


def _cycle():
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    cycle = coordinator.begin_cycle(WHEN, "origin")
    return coordinator, cycle


def _transition(coordinator, cycle, value):
    fact = build_house_fact(
        fact_type="signal",
        value=value,
        where=WHERE,
        when=WHEN,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    return AcceptedStateTransition(fact, coordinator.allocate_order(cycle))


def _owner(path, *, capacity=GLOBAL_LOSS_RESERVE_BYTES + 100_000):
    queue = FactRetryQueue(
        (
            LossStreamBinding("state.signal", "state", "signal", WHERE),
            LossStreamBinding("event.audit", "event", "audit.lifecycle", WHERE),
        ),
        capacity_bytes=capacity,
    )
    inventory = AccountingInventory()
    host = _store(path)
    return (
        LossFreeCycleOwner(queue, inventory, host, run_id="run", cycle_id=1),
        queue,
        inventory,
        host,
    )


def _event(coordinator, cycle, value):
    fact = build_house_fact(
        fact_type="audit.lifecycle",
        value=value,
        where=WHERE,
        when=WHEN,
        source=FactSource("system", "layer0.audit", correlation_id="origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, coordinator.allocate_order(cycle), "event")


@pytest.mark.asyncio
async def test_prepared_events_join_state_cycle_without_deduplicating_occurrences(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            owner.admit_state(_transition(coordinator, cycle, "first"))
            owner.admit_prepared_event(_event(coordinator, cycle, "same"))
            owner.admit_prepared_event(_event(coordinator, cycle, "same"))
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt = owner.dispatch()
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle(attempt, completion)
            assert queue.pending_orders == ()
            assert inventory.through_sequence == 4  # three appends and the marker
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
                ).fetchall() == [(1, "state"), (2, "event"), (3, "event")]
    finally:
        await host.aclose()


@pytest.mark.asyncio
@given(kinds=st.lists(st.sampled_from(("state", "event")), min_size=1, max_size=5))
@settings(max_examples=12, deadline=None)
async def test_mixed_append_kinds_keep_every_original_order(kinds):
    with TemporaryDirectory(prefix="heima-a1-events-") as directory:
        path = Path(directory) / "cycle.sqlite3"
        owner, _, inventory, host = _owner(path)
        coordinator, cycle = _cycle()
        try:
            async with host.exclusive():
                for index, kind in enumerate(kinds):
                    if kind == "state":
                        owner.admit_state(_transition(coordinator, cycle, f"value-{index}"))
                    else:
                        owner.admit_prepared_event(_event(coordinator, cycle, "same"))
                coordinator.capture_input_barrier(cycle)
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
                attempt = owner.dispatch()
                completion = await host.wait(attempt)
                assert completion.error is None
                owner.settle(attempt, completion)
                assert inventory.through_sequence == len(kinds) + 1
                with sqlite3.connect(path) as connection:
                    assert connection.execute(
                        "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
                    ).fetchall() == list(enumerate(kinds, 1))
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_state_fact_cannot_enter_prepared_event_path(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, _, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    try:
        state = _transition(coordinator, cycle, "first")
        prepared = prepare_pending_fact(state.fact, state.order, "state")
        with pytest.raises(ValueError, match="event semantics"):
            owner.admit_prepared_event(prepared)
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="blocked"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        assert inventory.through_sequence == 0
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_non_event_blocks_cycle(tmp_path):
    owner, _, inventory, host = _owner(tmp_path / "cycle.sqlite3")
    coordinator, cycle = _cycle()
    try:
        with pytest.raises(ValueError, match="event semantics"):
            owner.admit_prepared_event(
                prepare_pending_fact(
                    _event(coordinator, cycle, "invalid").fact,
                    AppendOrder(cycle.cycle_id, 1),
                    "state",
                )
            )
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="blocked"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        assert inventory.through_sequence == 0
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["blocked", "sealed", "committed"])
async def test_prepared_event_cannot_enter_closed_cycle(tmp_path, phase):
    owner, queue, inventory, host = _owner(tmp_path / "cycle.sqlite3")
    coordinator, cycle = _cycle()
    event = _event(coordinator, cycle, "first")
    try:
        async with host.exclusive():
            if phase == "blocked":
                with pytest.raises(ValueError, match="event semantics"):
                    owner.admit_prepared_event(
                        prepare_pending_fact(event.fact, event.candidate.order, "state")
                    )
            else:
                owner.admit_prepared_event(event)
                coordinator.capture_input_barrier(cycle)
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
                if phase == "committed":
                    attempt = owner.dispatch()
                    completion = await host.wait(attempt)
                    assert completion.error is None
                    owner.settle(attempt, completion)
            before = (inventory.through_sequence, queue.pending_orders)
            with pytest.raises(RuntimeError, match="blocked or closed"):
                owner.admit_prepared_event(event)
            assert (inventory.through_sequence, queue.pending_orders) == before
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_prepared_event_order_gap_blocks_cycle(tmp_path):
    owner, _, inventory, host = _owner(tmp_path / "cycle.sqlite3")
    coordinator, cycle = _cycle()
    try:
        coordinator.allocate_order(cycle)
        with pytest.raises(ValueError, match="without gaps"):
            owner.admit_prepared_event(_event(coordinator, cycle, "late"))
        assert inventory.through_sequence == 0
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_prepared_event_overflow_retains_accounting_obligation(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path, capacity=GLOBAL_LOSS_RESERVE_BYTES)
    coordinator, cycle = _cycle()
    try:
        with pytest.raises(RuntimeError, match="overflowed fact"):
            owner.admit_prepared_event(_event(coordinator, cycle, "event"))
        assert inventory.ranges()[0].outcome == "pending"
        assert queue.global_loss is not None
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="blocked"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@given(count=st.integers(min_value=0, max_value=4))
@settings(max_examples=5, deadline=None)
async def test_completed_cycle_writes_exact_fact_prefix_and_marker(count):
    with TemporaryDirectory(prefix="heima-loss-free-cycle-") as directory:
        path = Path(directory) / "cycle.sqlite3"
        owner, queue, inventory, host = _owner(path)
        coordinator, cycle = _cycle()
        try:
            async with host.exclusive():
                for index in range(count):
                    owner.admit_state(_transition(coordinator, cycle, f"value-{index}"))
                coordinator.capture_input_barrier(cycle)
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
                attempt = owner.dispatch()
                with pytest.raises(RuntimeError, match="already dispatched"):
                    owner.dispatch()
                completion = await host.wait(attempt)
                assert completion.error is None
                owner.settle(attempt, completion)
                assert queue.pending_orders == ()
                assert inventory.ranges()[0].outcome == "accounted"
                assert inventory.through_sequence == count + 1
                with sqlite3.connect(path) as connection:
                    assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (
                        count,
                    )
                    assert connection.execute(
                        "SELECT run_id, cycle_id FROM cycle_commit_markers_v1"
                    ).fetchall() == [("run", 1)]
                with pytest.raises(RuntimeError, match="committed"):
                    owner.dispatch()
        finally:
            await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["state", "event", "empty"])
async def test_locked_sqlite_retains_original_queue_and_accounting_for_explicit_retry(
    tmp_path, kind
):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    if kind == "state":
        owner.admit_state(_transition(coordinator, cycle, "first"))
    elif kind == "event":
        owner.admit_prepared_event(_event(coordinator, cycle, "first"))
    coordinator.capture_input_barrier(cycle)
    owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
    lock = sqlite3.connect(path, isolation_level=None)
    lock.execute("BEGIN EXCLUSIVE")
    try:
        async with host.exclusive():
            attempt = owner.dispatch()
            failure = await host.wait(attempt)
            assert failure.error is not None
            owner.settle(attempt, failure)
            assert len(queue.pending_orders) == (1 if kind == "empty" else 2)
            assert inventory.ranges()[0].outcome == "pending"
    finally:
        lock.execute("ROLLBACK")
        lock.close()
    try:
        async with host.exclusive():
            retry = owner.dispatch(retry_failed=True)
            success = await host.wait(retry)
            assert success.error is None
            owner.settle(retry, success)
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (
                    0 if kind == "empty" else 1,
                )
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["state", "event", "empty"])
async def test_post_commit_lost_receipt_replays_exact_cycle_once(tmp_path, kind):
    path = tmp_path / "cycle.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
    lose_first_receipt = {"value": True}

    class LostReceiptWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if lose_first_receipt["value"]:
                lose_first_receipt["value"] = False
                self.close()
                raise RuntimeError("injected lost receipt after COMMIT")
            return result

    host = SQLiteWriterHost(partial(LostReceiptWriter, path, busy_timeout_ms=0))
    queue = FactRetryQueue(
        (
            LossStreamBinding("state.signal", "state", "signal", WHERE),
            LossStreamBinding("event.audit", "event", "audit.lifecycle", WHERE),
        ),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000,
    )
    inventory = AccountingInventory()
    owner = LossFreeCycleOwner(queue, inventory, host, run_id="run", cycle_id=1)
    coordinator, cycle = _cycle()
    if kind == "state":
        owner.admit_state(_transition(coordinator, cycle, "first"))
    elif kind == "event":
        owner.admit_prepared_event(_event(coordinator, cycle, "first"))
    coordinator.capture_input_barrier(cycle)
    owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
    try:
        async with host.exclusive():
            first = owner.dispatch()
            uncertain = await host.wait(first)
            assert uncertain.error is not None
            owner.settle(first, uncertain)
            assert len(queue.pending_orders) == (1 if kind == "empty" else 2)
            assert inventory.ranges()[0].outcome == "pending"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (1,)
            replay = owner.dispatch(retry_failed=True)
            exact = await host.wait(replay)
            assert exact.error is None and exact.outcome is None
            owner.settle(replay, exact)
            assert queue.pending_orders == ()
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (
                    0 if kind == "empty" else 1,
                )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_overflow_blocks_fact_only_commit_without_erasing_obligation(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path, capacity=GLOBAL_LOSS_RESERVE_BYTES)
    coordinator, cycle = _cycle()
    try:
        with pytest.raises(RuntimeError, match="overflowed fact"):
            owner.admit_state(_transition(coordinator, cycle, "first"))
        assert inventory.ranges()[0].outcome == "pending"
        assert queue.global_loss is not None
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="blocked"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_unsealed_empty_cycle_has_no_completion_proof(tmp_path):
    owner, _, _, host = _owner(tmp_path / "cycle.sqlite3")
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="unsealed"):
                owner.dispatch()
            coordinator.end_cycle(cycle)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_empty_completed_cycle_commits_one_marker_and_accounts_it(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt = owner.dispatch()
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle(attempt, completion)
            assert queue.pending_orders == ()
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
                assert connection.execute(
                    "SELECT run_id, cycle_id FROM cycle_commit_markers_v1"
                ).fetchall() == [("run", 1)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_empty_cycle_marker_overflow_refuses_unaccounted_success(tmp_path):
    path = tmp_path / "marker-overflow.sqlite3"
    owner, queue, inventory, host = _owner(path, capacity=GLOBAL_LOSS_RESERVE_BYTES)
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            coordinator.capture_input_barrier(cycle)
            with pytest.raises(RuntimeError, match="overflowed boundary"):
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            assert queue.pending_orders == ()
            assert queue.global_loss is not None
            assert inventory.ranges()[0].outcome == "pending"
            with pytest.raises(RuntimeError, match="unsealed"):
                owner.dispatch()
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_empty_cycle_rejects_loss_that_opens_after_seal(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path, capacity=GLOBAL_LOSS_RESERVE_BYTES + 1000)
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            later = build_house_fact(
                fact_type="signal",
                value="x" * 5000,
                where=WHERE,
                when=EvidenceInstant("2026-10-19T10:00:01.000000+00:00"),
                source=FactSource("sensor", "sensor.a", correlation_id="next"),
                confidence=1,
            ).fact
            queue.admit(prepare_pending_fact(later, AppendOrder(2, 1), "state"))
            assert queue.global_loss is not None
            with pytest.raises(RuntimeError, match="newly queued loss marker"):
                owner.dispatch()
            assert inventory.ranges()[0].outcome == "pending"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_empty_cycle_rejects_stream_loss_that_opens_after_seal(tmp_path):
    first_at = EvidenceInstant("2026-10-19T10:00:01.000000+00:00")
    second_at = EvidenceInstant("2026-10-19T10:00:02.000000+00:00")

    def prepared(when, cycle_id):
        fact = build_house_fact(
            fact_type="signal",
            value="x" * 500,
            where=WHERE,
            when=when,
            source=FactSource("sensor", "sensor.a", correlation_id="next"),
            confidence=1,
        ).fact
        return prepare_pending_fact(fact, AppendOrder(cycle_id, 1), "state")

    first, second = prepared(first_at, 2), prepared(second_at, 3)
    marker_bytes = len(
        StreamQueueLoss("state.signal", first_at, first_at).projection().canonical_bytes
    )
    owner, queue, inventory, host = _owner(
        tmp_path / "cycle.sqlite3",
        capacity=GLOBAL_LOSS_RESERVE_BYTES + second.byte_size + marker_bytes + MARKER_BYTES,
    )
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            queue.admit(first)
            queue.admit(second)
            assert queue.stream_losses
            assert queue.global_loss is None
            with pytest.raises(RuntimeError, match="newly queued loss marker"):
                owner.dispatch()
            assert inventory.ranges()[0].outcome == "pending"
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_unregistered_final_append_cannot_be_written_as_complete_cycle(tmp_path):
    owner, queue, inventory, host = _owner(tmp_path / "cycle.sqlite3")
    coordinator, cycle = _cycle()
    try:
        owner.admit_state(_transition(coordinator, cycle, "first"))
        coordinator.capture_input_barrier(cycle)
        coordinator.allocate_order(cycle)
        with pytest.raises(ValueError, match="every allocated append"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        assert len(queue.pending_orders) == 1
        assert inventory.ranges()[0].outcome == "pending"
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("audit_position", ["before", "between", "after"])
async def test_independent_audit_cannot_be_omitted_from_cycle_batch(tmp_path, audit_position):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    try:
        if audit_position == "before":
            inventory.register("audit")
        owner.admit_state(_transition(coordinator, cycle, "first"))
        if audit_position == "between":
            inventory.register("audit")
        owner.admit_state(_transition(coordinator, cycle, "second"))
        if audit_position == "after":
            inventory.register("audit")
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="independent obligation"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        assert len(queue.pending_orders) == 2
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM cycle_commit_markers_v1"
            ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_independent_audit_after_seal_blocks_dispatch(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, inventory, host = _owner(path)
    coordinator, cycle = _cycle()
    try:
        async with host.exclusive():
            owner.admit_state(_transition(coordinator, cycle, "first"))
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            inventory.register("audit")
            with pytest.raises(RuntimeError, match="independent obligation"):
                owner.dispatch()
            assert len(queue.pending_orders) == 2
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (0,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@given(count=st.integers(min_value=1, max_value=5), audit_offset=st.integers(0, 5))
@settings(max_examples=15, deadline=None)
async def test_any_independent_audit_position_prevents_fact_only_commit(count, audit_offset):
    with TemporaryDirectory(prefix="heima-a1-audit-") as directory:
        path = Path(directory) / "cycle.sqlite3"
        owner, _, inventory, host = _owner(path)
        coordinator, cycle = _cycle()
        position = audit_offset % (count + 1)
        try:
            for index in range(count + 1):
                if index == position:
                    inventory.register("audit")
                if index < count:
                    owner.admit_state(_transition(coordinator, cycle, f"value-{index}"))
            coordinator.capture_input_barrier(cycle)
            with pytest.raises(RuntimeError, match="independent obligation"):
                owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            assert inventory.ranges()[0].outcome == "pending"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (0,)
        finally:
            await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [-1, 0, 1])
async def test_queue_capacity_boundary_is_fail_closed(tmp_path, offset):
    coordinator, cycle = _cycle()
    transition = _transition(coordinator, cycle, "first")
    prepared = prepare_pending_fact(transition.fact, transition.order, "state")
    owner, queue, inventory, host = _owner(
        tmp_path / "cycle.sqlite3",
        capacity=GLOBAL_LOSS_RESERVE_BYTES + prepared.byte_size + offset,
    )
    try:
        if offset < 0:
            with pytest.raises(RuntimeError, match="overflowed fact"):
                owner.admit_state(transition)
            assert inventory.ranges()[0].outcome == "pending"
            assert queue.global_loss is not None
        else:
            owner.admit_state(transition)
            assert queue.pending_orders == (transition.order,)
            assert queue.global_loss is None
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_existing_global_loss_marker_cannot_be_silently_acknowledged(tmp_path):
    path = tmp_path / "cycle.sqlite3"
    owner, queue, _, host = _owner(path, capacity=GLOBAL_LOSS_RESERVE_BYTES + 1000)
    prior_fact = build_house_fact(
        fact_type="signal",
        value="x" * 5000,
        where=WHERE,
        when=EvidenceInstant("2026-10-19T09:59:59.000000+00:00"),
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    queue.admit(prepare_pending_fact(prior_fact, AppendOrder(0, 1), "state"))
    assert queue.global_loss is not None
    coordinator, cycle = _cycle()
    try:
        owner.admit_state(_transition(coordinator, cycle, "short"))
        coordinator.capture_input_barrier(cycle)
        with pytest.raises(RuntimeError, match="queued loss markers"):
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
        assert queue.global_loss is not None
    finally:
        await host.aclose()
