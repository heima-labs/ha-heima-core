"""A2 queue snapshots compose loss, facts and validity under real SQLite."""

import asyncio
import sqlite3
from dataclasses import replace
from functools import partial
from pathlib import Path
from threading import Event

import pytest
from hypothesis import given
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
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    baseline_seed_current,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import QueueAttemptBatchWrite
from custom_components.heima.v3.storage.sqlite_queue_loss import prepare_queue_loss_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

WHERE = Location("casa")
BINDINGS = (LossStreamBinding("state.signal", "state", "signal", WHERE),)


def _item(cycle: int, ordinal: int, value: str):
    when = EvidenceInstant(f"2026-10-19T10:00:{cycle:02d}.000000+00:00")
    fact = build_house_fact(
        fact_type="signal",
        where=WHERE,
        value=value,
        when=when,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), "state")


def _schema(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)


def _cycle(cycle: int, *items):
    return CycleFactBatchWrite(
        "run",
        CycleCommitMarker(cycle, EvidenceInstant(f"2026-10-19T10:00:{cycle:02d}.000001+00:00")),
        tuple(items),
    )


@given(st.integers(min_value=1, max_value=30))
def test_queue_batch_requires_original_leased_reference(cycle):
    item = _item(cycle, 1, "reading")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    equal_copy = prepare_pending_fact(item.fact, item.candidate.order, "state")
    assert equal_copy == item and equal_copy is not item
    with pytest.raises(ValueError, match="original leased references"):
        QueueAttemptBatchWrite(attempt, BINDINGS, _cycle(cycle, equal_copy))


def test_marker_only_batch_requires_epoch_and_registered_stream():
    lost = _item(1, 1, "lost")
    global_queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    global_queue.admit(lost)
    global_attempt = global_queue.lease_through(lost.candidate.order)
    with pytest.raises(ValueError, match="stable epoch id"):
        QueueAttemptBatchWrite(global_attempt, BINDINGS, None)
    assert QueueAttemptBatchWrite(global_attempt, BINDINGS, None, epoch_id="epoch-1")

    a, b = _item(1, 1, "a"), _item(2, 1, "b")
    stream_queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + b.byte_size
        + len(
            StreamQueueLoss("state.signal", a.fact.when, a.fact.when).projection().canonical_bytes
        ),
    )
    stream_queue.admit(a)
    stream_queue.admit(b)
    attempt = stream_queue.lease_through(b.candidate.order)
    assert attempt.stream_losses
    with pytest.raises(ValueError, match="no staged source binding"):
        QueueAttemptBatchWrite(attempt, (), _cycle(2, b))


def test_exact_queue_snapshot_replay_is_a_sql_noop(tmp_path):
    path = tmp_path / "replay.sqlite3"
    _schema(path)
    item = _item(1, 1, "reading")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    write = QueueAttemptBatchWrite(attempt, BINDINGS, _cycle(1, item))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(write) is True
        assert writer.run(write) is False
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (1,)


def test_invalid_seed_rolls_back_global_marker_and_fact_batch(tmp_path):
    path = tmp_path / "rollback.sqlite3"
    _schema(path)
    lost = _item(1, 1, "lost")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    queue.admit(lost)
    marker = queue.global_loss
    assert marker is not None
    queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    fresh = _item(2, 1, "fresh")
    queue.admit(fresh)
    attempt = queue.lease_through(fresh.candidate.order)
    wrong_marker = replace(
        marker, first_lost_at=EvidenceInstant("2026-10-19T10:00:00.000000+00:00")
    )
    write = QueueAttemptBatchWrite(
        attempt,
        BINDINGS,
        _cycle(2, fresh),
        epoch_id="epoch-1",
        seeds=(BaselineSeedWrite("epoch-1", wrong_marker, "run", fresh),),
    )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    with pytest.raises(ValueError, match="stale or missing global invalidation"):
        writer.run(write)
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT count(*) FROM global_queue_loss_epochs_v1"
        ).fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM state_baseline_seeds_v1").fetchone() == (0,)


@pytest.mark.asyncio
@pytest.mark.parametrize("first_write_fails", [False, True])
async def test_late_overflow_survives_prior_in_flight_receipt(tmp_path, first_write_fails):
    path = tmp_path / "a2.sqlite3"
    _schema(path)
    a, b, c = _item(1, 1, "a"), _item(2, 1, "b"), _item(2, 2, "c")
    marker_bytes = len(
        StreamQueueLoss("state.signal", a.fact.when, a.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + a.byte_size + b.byte_size + marker_bytes,
    )
    queue.admit(a)
    old = queue.lease_through(a.candidate.order)
    started, release = Event(), Event()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    first_write = QueueAttemptBatchWrite(old, BINDINGS, _cycle(1, a))

    def held_write(connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("held writer was not released")
        if first_write_fails:
            raise RuntimeError("injected worker failure before COMMIT")
        return TransactionResult(None, first_write(connection))

    try:
        first = host.dispatch("facts", held_write, write_pending=True)
        assert await asyncio.to_thread(started.wait, 5)
        queue.admit(b)
        outcome = queue.admit(c)
        assert outcome.discarded == (a.candidate.order,)
        assert queue.detached_in_flight_bytes == a.byte_size
        assert queue.stream_losses
        release.set()
        completion = await host.wait(first)
        assert (completion.error is not None) == first_write_fails
        host.settle(first, completion, retained=first_write_fails)
        if first_write_fails:
            queue.retry(old)
        else:
            queue.acknowledge(old)
        assert queue.stream_losses  # Earlier receipt cannot clear later loss.
        later = queue.lease_through(c.candidate.order)
        second_write = QueueAttemptBatchWrite(later, BINDINGS, _cycle(2, b, c))
        second = host.dispatch(
            "facts",
            lambda connection: TransactionResult(None, second_write(connection)),
            write_pending=True,
            retry_failed=first_write_fails,
        )
        completed = await host.wait(second)
        assert completed.error is None
        host.settle(second, completed, retained=False)
        queue.acknowledge(later)
        assert queue.stream_losses == ()
        with sqlite3.connect(path) as connection:
            expected_facts = [(2, 1), (2, 2)] if first_write_fails else [(1, 1), (2, 1), (2, 2)]
            assert (
                connection.execute(
                    "SELECT cycle_id, ordinal FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
                ).fetchall()
                == expected_facts
            )
            assert connection.execute(
                "SELECT stream_ref, first_lost_at, last_lost_at FROM stream_queue_losses_v1"
            ).fetchall() == [("state.signal", a.fact.when, a.fact.when)]
    finally:
        release.set()
        await host.aclose()


@pytest.mark.asyncio
async def test_global_opening_and_fresh_baseline_are_atomic_with_their_batches(tmp_path):
    path = tmp_path / "global.sqlite3"
    _schema(path)
    lost = _item(1, 1, "lost")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    outcome = queue.admit(lost)
    assert outcome.discarded == (lost.candidate.order,)
    marker = queue.global_loss
    assert marker is not None
    opening = queue.lease_through(lost.candidate.order)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    try:
        opening_write = QueueAttemptBatchWrite(opening, BINDINGS, None, epoch_id="epoch-1")
        first = host.dispatch(
            "facts",
            lambda connection: TransactionResult(None, opening_write(connection)),
            write_pending=True,
        )
        completion = await host.wait(first)
        assert completion.error is None
        host.settle(first, completion, retained=False)
        queue.acknowledge(opening)
        queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 100_000)
        fresh = _item(2, 1, "fresh")
        queue.admit(fresh)
        seed = BaselineSeedWrite("epoch-1", marker, "run", fresh)
        next_attempt = queue.lease_through(fresh.candidate.order)
        write = QueueAttemptBatchWrite(next_attempt, BINDINGS, _cycle(2, fresh), seeds=(seed,))
        second = host.dispatch(
            "facts",
            lambda connection: TransactionResult(None, write(connection)),
            write_pending=True,
        )
        completed = await host.wait(second)
        assert completed.error is None
        host.settle(second, completed, retained=False)
        queue.acknowledge(next_attempt)
        with sqlite3.connect(path) as connection:
            connection.execute("BEGIN")
            assert baseline_seed_current(connection, fact_identity_key(fresh.fact))
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_global_marker_extended_during_write_needs_a_second_commit(tmp_path):
    path = tmp_path / "extension.sqlite3"
    _schema(path)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    first_lost = _item(1, 1, "first")
    second_lost = _item(2, 1, "second")
    queue.admit(first_lost)
    older = queue.lease_through(first_lost.candidate.order)
    old_marker = older.global_loss
    assert old_marker is not None
    started, release = Event(), Event()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    first_write = QueueAttemptBatchWrite(older, BINDINGS, None, epoch_id="epoch-1")

    def held_write(connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("held writer was not released")
        return TransactionResult(None, first_write(connection))

    try:
        dispatched = host.dispatch("facts", held_write, write_pending=True)
        assert await asyncio.to_thread(started.wait, 5)
        queue.admit(second_lost)
        assert queue.global_loss is not old_marker
        release.set()
        completed = await host.wait(dispatched)
        assert completed.error is None
        host.settle(dispatched, completed, retained=False)
        queue.acknowledge(older)
        assert queue.global_loss is not None
        newer = queue.lease_through(second_lost.candidate.order)
        write = QueueAttemptBatchWrite(newer, BINDINGS, None, epoch_id="epoch-1")
        second = host.dispatch(
            "facts",
            lambda connection: TransactionResult(None, write(connection)),
            write_pending=True,
        )
        result = await host.wait(second)
        assert result.error is None
        host.settle(second, result, retained=False)
        queue.acknowledge(newer)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT last_lost_at, invalidation_cycle_id FROM global_queue_loss_epochs_v1"
            ).fetchone() == (second_lost.fact.when, 2)
    finally:
        release.set()
        await host.aclose()
