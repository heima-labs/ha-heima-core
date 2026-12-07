"""A2 queue snapshots compose loss, facts and validity under real SQLite."""

import asyncio
import sqlite3
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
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
from custom_components.heima.v3.runtime.pending_cycle_marker import prepare_pending_cycle_marker
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    baseline_seed_current,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
    probe_cycle_batch,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import (
    QueueAttemptBatchWrite,
    _metadata_rearm,
    probe_queue_batch,
    probe_stream_queue_batch,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import prepare_queue_loss_schema
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

WHERE = Location("casa")
BINDINGS = (LossStreamBinding("state.signal", "state", "signal", WHERE),)


@pytest.mark.spec("CA4-235/S4")
@pytest.mark.parametrize(
    ("loss", "marked", "seed", "expected"),
    (
        (False, False, False, False),
        (True, False, False, True),
        (False, True, False, True),
        (False, False, True, True),
    ),
)
def test_metadata_batch_rearm_sources(loss, marked, seed, expected):
    assert _metadata_rearm(loss, marked, seed) is expected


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
        prepare_retention_marker_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)


def _cycle(cycle: int, *items):
    return CycleFactBatchWrite(
        "run",
        CycleCommitMarker(cycle, EvidenceInstant(f"2026-10-19T10:00:{cycle:02d}.000001+00:00")),
        tuple(items),
    )


def _chain_cycle(cycle: int):
    instant = datetime(2026, 10, 19, 10, tzinfo=timezone.utc) + timedelta(seconds=cycle)
    when = EvidenceInstant(instant.isoformat(timespec="microseconds"))
    completed_at = EvidenceInstant(
        (instant + timedelta(microseconds=1)).isoformat(timespec="microseconds")
    )
    fact = build_house_fact(
        fact_type="signal",
        where=WHERE,
        value=f"reading-{cycle}",
        when=when,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    record = prepare_pending_fact(fact, AppendOrder(cycle, 1), "state")
    return record, CycleFactBatchWrite("run", CycleCommitMarker(cycle, completed_at), (record,))


def _queued_boundary(cycle: int):
    generation = object.__new__(PreparedStateProducerGeneration)
    owner = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=cycle - 1)
    when = EvidenceInstant(f"2026-10-19T10:00:{cycle:02d}.000000+00:00")
    context = owner.begin_cycle(when, "boundary")
    owner.capture_input_barrier(context)
    completed = owner.complete_cycle(context)
    marker = CycleCommitMarker(cycle, when)
    return prepare_pending_cycle_marker(completed, marker)


def _queued_boundary_after_fact(cycle: int, marker: CycleCommitMarker):
    generation = object.__new__(PreparedStateProducerGeneration)
    owner = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=cycle - 1)
    when = EvidenceInstant(f"2026-10-19T10:00:{cycle:02d}.000000+00:00")
    context = owner.begin_cycle(when, "boundary")
    owner.capture_input_barrier(context)
    assert owner.allocate_order(context) == AppendOrder(cycle, 1)
    return prepare_pending_cycle_marker(owner.complete_cycle(context), marker)


def test_leased_boundary_requires_exact_cycle_marker_in_sql_batch(tmp_path):
    path = tmp_path / "leased-boundary.sqlite3"
    _schema(path)
    boundary = _queued_boundary(1)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 10_000)
    queue.admit_boundary(boundary)
    attempt = queue.lease_through(boundary.candidate.order)
    with pytest.raises(ValueError, match="Leased cycle boundary"):
        QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(2),))
    equal_marker = CycleCommitMarker(1, boundary.marker.completed_at)
    with pytest.raises(ValueError, match="Leased cycle boundary"):
        QueueAttemptBatchWrite(attempt, BINDINGS, (CycleFactBatchWrite("run", equal_marker, ()),))
    write = QueueAttemptBatchWrite(
        attempt, BINDINGS, (CycleFactBatchWrite("run", boundary.marker, ()),)
    )
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        assert write(connection)
        assert probe_queue_batch(connection, write) == "exact"
    queue.acknowledge(attempt)
    assert queue.pending_orders == ()


def test_leased_prior_boundary_may_be_proved_by_exact_committed_predecessor(tmp_path):
    path = tmp_path / "committed-boundary-predecessor.sqlite3"
    _schema(path)
    old, new = _queued_boundary(1), _queued_boundary(2)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 10_000)
    queue.admit_boundary(old)
    first_attempt = queue.lease_through(old.candidate.order)
    first = QueueAttemptBatchWrite(
        first_attempt, BINDINGS, (CycleFactBatchWrite("run", old.marker, ()),)
    )
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        assert first(connection)
    queue.retry(first_attempt)
    queue.admit_boundary(new)
    later_attempt = queue.lease_through(new.candidate.order)
    later = QueueAttemptBatchWrite(
        later_attempt,
        BINDINGS,
        (CycleFactBatchWrite("run", new.marker, ()),),
        committed_prior=first,
    )
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        assert later(connection)
        assert probe_queue_batch(connection, later) == "exact"
    queue.acknowledge(later_attempt)
    assert queue.pending_orders == ()


def test_absent_prior_cycle_can_declare_its_evicted_boundary_without_writing_it(tmp_path):
    path = tmp_path / "lost-prior-boundary.sqlite3"
    _schema(path)
    old_fact, old_batch = _chain_cycle(1)
    old_boundary = _queued_boundary_after_fact(1, old_batch.marker)
    new_boundary = _queued_boundary(2)
    queue = FactRetryQueue(
        BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old_boundary.byte_size
    )
    assert not queue.admit(old_fact).retained
    assert queue.admit_boundary(old_boundary).retained
    admission = queue.admit_boundary(new_boundary)
    assert admission.discarded == (old_boundary.candidate.order,)
    attempt = queue.lease_through(new_boundary.candidate.order)
    new_batch = CycleFactBatchWrite("run", new_boundary.marker, ())
    with pytest.raises(ValueError, match="durable marker"):
        QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (new_batch,),
            epoch_id="epoch",
            prior_cycle=old_batch,
            prior_status="absent",
        )
    equal_copy = _queued_boundary_after_fact(1, CycleCommitMarker(1, old_batch.marker.completed_at))
    with pytest.raises(ValueError, match="original cycle marker"):
        QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (new_batch,),
            epoch_id="epoch",
            prior_cycle=old_batch,
            prior_status="absent",
            lost_prior_boundary=equal_copy,
        )
    write = QueueAttemptBatchWrite(
        attempt,
        BINDINGS,
        (new_batch,),
        epoch_id="epoch",
        prior_cycle=old_batch,
        prior_status="absent",
        lost_prior_boundary=old_boundary,
    )
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        assert write(connection)
        assert probe_queue_batch(connection, write) == "exact"
        assert connection.execute(
            "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
        ).fetchall() == [(2,)]
    queue.acknowledge(attempt)


def test_long_exact_predecessor_chain_uses_iterative_validation_and_probe(tmp_path):
    """A long run of lost receipts must not consume Python call-stack depth."""
    path = tmp_path / "predecessor-chain.sqlite3"
    _schema(path)
    prior = None
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        for cycle in range(1, 91):
            record, batch = _chain_cycle(cycle)
            queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
            queue.admit(record)
            attempt = queue.lease_through(record.candidate.order)
            current = QueueAttemptBatchWrite(attempt, BINDINGS, (batch,), committed_prior=prior)
            assert current(connection)
            prior = current
        assert prior is not None
        depth = 0
        frame = sys._getframe()
        while frame is not None:
            depth += 1
            frame = frame.f_back
        original_limit = sys.getrecursionlimit()
        try:
            sys.setrecursionlimit(depth + 70)
            assert probe_queue_batch(connection, prior) == "exact"
        finally:
            sys.setrecursionlimit(original_limit)


@given(st.integers(min_value=2, max_value=12))
def test_generated_predecessor_chain_requires_each_exact_cycle(length):
    with sqlite3.connect(":memory:") as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_retention_marker_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)
        prior = None
        for cycle in range(1, length + 1):
            record, batch = _chain_cycle(cycle)
            queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
            queue.admit(record)
            operation = QueueAttemptBatchWrite(
                queue.lease_through(record.candidate.order),
                BINDINGS,
                (batch,),
                committed_prior=prior,
            )
            assert operation(connection)
            prior = operation
        assert prior is not None
        assert probe_queue_batch(connection, prior) == "exact"
        connection.execute("DELETE FROM cycle_facts_v1 WHERE cycle_id = 1")
        connection.execute("DELETE FROM cycle_commit_markers_v1 WHERE cycle_id = 1")
        with pytest.raises(ValueError, match="Committed prior batch is not durably exact"):
            probe_queue_batch(connection, prior)


def test_predecessor_chain_rejects_reference_cycle():
    first = _item(1, 1, "first")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(first)
    operation = QueueAttemptBatchWrite(
        queue.lease_through(first.candidate.order), BINDINGS, (_cycle(1, first),)
    )
    object.__setattr__(operation, "committed_prior", operation)
    with pytest.raises(ValueError, match="chain contains a cycle"):
        operation.__post_init__()


@given(st.integers(min_value=1, max_value=30))
def test_queue_batch_requires_original_leased_reference(cycle):
    item = _item(cycle, 1, "reading")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    equal_copy = prepare_pending_fact(item.fact, item.candidate.order, "state")
    assert equal_copy == item and equal_copy is not item
    with pytest.raises(ValueError, match="original leased references"):
        QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(cycle, equal_copy),))


def test_marker_only_batch_requires_epoch_and_registered_stream():
    lost = _item(1, 1, "lost")
    global_queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    global_queue.admit(lost)
    global_attempt = global_queue.lease_through(lost.candidate.order)
    with pytest.raises(ValueError, match="stable epoch id"):
        QueueAttemptBatchWrite(global_attempt, BINDINGS, ())
    assert QueueAttemptBatchWrite(global_attempt, BINDINGS, (), epoch_id="epoch-1")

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
        QueueAttemptBatchWrite(attempt, (), (_cycle(2, b),))


def test_exact_queue_snapshot_replay_is_a_sql_noop(tmp_path):
    path = tmp_path / "replay.sqlite3"
    _schema(path)
    item = _item(1, 1, "reading")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    write = QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1, item),))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(write).changed is True
        assert writer.run(write).changed is False
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (1,)


def test_cycle_only_queue_batch_probe_classifies_absent_exact_and_partial(tmp_path):
    path = tmp_path / "cycle-only-probe.sqlite3"
    _schema(path)
    item = _item(1, 1, "reading")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    write = QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1, item),))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "absent"
        assert writer.run(write)
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "exact"
        with sqlite3.connect(path) as connection:
            connection.execute("DELETE FROM cycle_facts_v1")
        with pytest.raises(ValueError, match="partial"):
            writer.run(lambda connection: probe_queue_batch(connection, write))
    finally:
        writer.close()


def test_later_cycle_can_prove_a_loss_free_predecessor(tmp_path):
    path = tmp_path / "loss-free-predecessor.sqlite3"
    _schema(path)
    first, second = _item(1, 1, "first"), _item(2, 1, "second")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(first)
    old_attempt = queue.lease_through(first.candidate.order)
    old_write = QueueAttemptBatchWrite(old_attempt, BINDINGS, (_cycle(1, first),))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(old_write)
        queue.retry(old_attempt)
        queue.admit(second)
        later_attempt = queue.lease_through(second.candidate.order)
        later_write = QueueAttemptBatchWrite(
            later_attempt, BINDINGS, (_cycle(2, second),), committed_prior=old_write
        )
        assert writer.run(later_write)
        assert writer.run(lambda connection: probe_queue_batch(connection, later_write)) == "exact"
    finally:
        writer.close()


def test_one_queue_lease_merges_three_completed_cycles_retention_signals(tmp_path):
    path = tmp_path / "three-cycles.sqlite3"
    _schema(path)
    first, second, third = _item(1, 1, "first"), _item(2, 1, "second"), _item(3, 1, "third")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(first)
    queue.admit(second)
    queue.admit(third)
    attempt = queue.lease_through(third.candidate.order)
    write = QueueAttemptBatchWrite(
        attempt, BINDINGS, cycle_batches=(_cycle(1, first), _cycle(2, second), _cycle(3, third))
    )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        result = writer.run(write)
        assert result.changed is True
        assert result.newly_evictable == (("signal", first.fact.when),)
        assert result.count_due_types == ()
        assert result.watermark_due is True
        assert result.metadata_rearm is False
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
        ).fetchall() == [(1,), (2,), (3,)]


@pytest.mark.spec("CA4-235/S4")
@pytest.mark.parametrize(
    ("marker_when", "expected"),
    (
        (None, False),
        ("2026-10-19T10:00:01.000000+00:00", False),
        ("2026-10-19T10:00:00.000000+00:00", True),
    ),
)
def test_marked_state_later_record_rearms_metadata(tmp_path, marker_when, expected):
    path = tmp_path / "marked-state.sqlite3"
    _schema(path)
    item = _item(1, 1, "later")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(item)
    attempt = queue.lease_through(item.candidate.order)
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        if marker_when is not None:
            writer.run(
                lambda db: db.execute(
                    "INSERT INTO stream_early_pruning_v1 VALUES (?, ?)",
                    (BINDINGS[0].stream_ref, marker_when),
                ).close()
            )
        result = writer.run(QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1, item),)))
        assert result.metadata_rearm is expected
    finally:
        writer.close()


@pytest.mark.parametrize("prior_durable", [False, True])
def test_later_lease_proves_uncertain_prior_before_writing_new_cycle(tmp_path, prior_durable):
    path = tmp_path / "later-lease.sqlite3"
    _schema(path)
    first = _item(1, 1, "X" * 200)
    second, third = _item(2, 1, "2"), _item(3, 1, "3")
    marker_bytes = len(
        StreamQueueLoss("state.signal", first.fact.when, first.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + second.byte_size
        + third.byte_size
        + marker_bytes,
    )
    queue.admit(first)
    queue.admit(second)
    prior_attempt = queue.lease_through(second.candidate.order)
    assert prior_attempt.stream_losses
    prior = QueueAttemptBatchWrite(prior_attempt, BINDINGS, (_cycle(1), _cycle(2, second)))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        if prior_durable:
            assert writer.run(prior)
        queue.retry(prior_attempt)
        queue.admit(third)
        assert second.candidate.order in queue.pending_orders
        later_attempt = queue.lease_through(third.candidate.order)
        later = QueueAttemptBatchWrite(
            later_attempt,
            BINDINGS,
            (_cycle(3, third),),
            committed_prior=prior,
        )
        if prior_durable:
            assert writer.run(later)
            queue.acknowledge(later_attempt)
            assert queue.pending_orders == ()
        else:
            with pytest.raises(ValueError, match="prior.*durable|prior.*exact"):
                writer.run(later)
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
        ).fetchall() == ([(1,), (2,), (3,)] if prior_durable else [])


@given(st.integers(min_value=1, max_value=27))
def test_committed_prior_membership_keeps_only_new_original_refs(first_cycle):
    first = _item(first_cycle, 1, "X" * 200)
    second = _item(first_cycle + 1, 1, "2")
    third = _item(first_cycle + 2, 1, "3")
    marker_bytes = len(
        StreamQueueLoss("state.signal", first.fact.when, first.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + second.byte_size
        + third.byte_size
        + marker_bytes,
    )
    queue.admit(first)
    queue.admit(second)
    prior_attempt = queue.lease_through(second.candidate.order)
    prior = QueueAttemptBatchWrite(
        prior_attempt,
        BINDINGS,
        (_cycle(first_cycle), _cycle(first_cycle + 1, second)),
    )
    queue.retry(prior_attempt)
    queue.admit(third)
    later_attempt = queue.lease_through(third.candidate.order)
    assert QueueAttemptBatchWrite(
        later_attempt,
        BINDINGS,
        (_cycle(first_cycle + 2, third),),
        committed_prior=prior,
    )
    with pytest.raises(ValueError, match="original leased references"):
        QueueAttemptBatchWrite(
            later_attempt,
            BINDINGS,
            (_cycle(first_cycle + 2),),
            committed_prior=prior,
        )
    with pytest.raises(ValueError, match="must precede new cycles"):
        QueueAttemptBatchWrite(
            later_attempt,
            BINDINGS,
            (_cycle(first_cycle + 1, second), _cycle(first_cycle + 2, third)),
            committed_prior=prior,
        )


def test_large_committed_prior_lease_keeps_new_fact_membership():
    prior_items = tuple(_item(1, ordinal, "old") for ordinal in range(1, 1025))
    new_item = _item(2, 1, "new")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 1_000_000)
    for item in prior_items:
        queue.admit(item)
    prior_attempt = queue.lease_through(prior_items[-1].candidate.order)
    prior = QueueAttemptBatchWrite(prior_attempt, BINDINGS, (_cycle(1, *prior_items),))
    queue.retry(prior_attempt)
    queue.admit(new_item)
    later_attempt = queue.lease_through(new_item.candidate.order)
    assert QueueAttemptBatchWrite(
        later_attempt, BINDINGS, (_cycle(2, new_item),), committed_prior=prior
    )
    with pytest.raises(ValueError, match="original leased references"):
        QueueAttemptBatchWrite(later_attempt, BINDINGS, (_cycle(2),), committed_prior=prior)


def test_multi_cycle_queue_snapshot_rejects_order_run_and_omission():
    first, second = _item(1, 1, "first"), _item(2, 1, "second")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(first)
    queue.admit(second)
    attempt = queue.lease_through(second.candidate.order)
    with pytest.raises(ValueError, match="strict cycle order"):
        QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(2, second), _cycle(1, first)))
    with pytest.raises(ValueError, match="mix run ids"):
        QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (_cycle(1, first), replace(_cycle(2, second), run_id="other")),
        )
    with pytest.raises(ValueError, match="every leased fact"):
        QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1, first),))


def test_absent_prior_cycle_requires_loss_marker_for_each_original_fact():
    old, current = _item(1, 1, "old"), _item(2, 1, "current")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    queue.admit(current)
    attempt = queue.lease_through(current.candidate.order)
    with pytest.raises(ValueError, match="no matching durable loss declaration"):
        QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (_cycle(1), _cycle(2, current)),
            prior_cycle=_cycle(1, old),
            prior_status="absent",
        )


def test_changed_prior_cycle_probe_aborts_loss_write_atomically(tmp_path):
    path = tmp_path / "changed-prior.sqlite3"
    _schema(path)
    old, current = _item(1, 1, "old"), _item(2, 1, "current")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old.fact.when, old.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + current.byte_size + marker_bytes,
    )
    queue.admit(old)
    queue.admit(current)
    attempt = queue.lease_through(current.candidate.order)
    write = QueueAttemptBatchWrite(
        attempt,
        BINDINGS,
        (_cycle(1), _cycle(2, current)),
        prior_cycle=_cycle(1, old),
        prior_status="absent",
    )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(_cycle(1, old))  # Simulate a previously lost success receipt.
    with pytest.raises(ValueError, match="changed before loss reconciliation"):
        writer.run(write)
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM stream_queue_losses_v1").fetchone() == (0,)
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
        (_cycle(2, fresh),),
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
    first_write = QueueAttemptBatchWrite(old, BINDINGS, (_cycle(1, a),))

    def held_write(connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("held writer was not released")
        if first_write_fails:
            raise RuntimeError("injected worker failure before COMMIT")
        return TransactionResult(None, first_write(connection))

    try:
        async with host.exclusive():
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
            second_write = QueueAttemptBatchWrite(later, BINDINGS, (_cycle(2, b, c),))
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
        async with host.exclusive():
            opening_write = QueueAttemptBatchWrite(opening, BINDINGS, (), epoch_id="epoch-1")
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
            write = QueueAttemptBatchWrite(
                next_attempt, BINDINGS, (_cycle(2, fresh),), seeds=(seed,)
            )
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
    first_write = QueueAttemptBatchWrite(older, BINDINGS, (), epoch_id="epoch-1")

    def held_write(connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("held writer was not released")
        return TransactionResult(None, first_write(connection))

    try:
        async with host.exclusive():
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
            write = QueueAttemptBatchWrite(newer, BINDINGS, (), epoch_id="epoch-1")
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


@pytest.mark.asyncio
@pytest.mark.parametrize("commit_before_lost_receipt", [False, True])
async def test_evicted_fact_uncertain_receipt_is_probed_without_replay(
    tmp_path, commit_before_lost_receipt
):
    path = tmp_path / "uncertain.sqlite3"
    _schema(path)
    old_fact, newer_fact = _item(1, 1, "old"), _item(2, 1, "new")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old_fact.byte_size + marker_bytes,
    )
    queue.admit(old_fact)
    leased = queue.lease_through(old_fact.candidate.order)
    started, release = Event(), Event()
    original_write = QueueAttemptBatchWrite(leased, BINDINGS, (_cycle(1, old_fact),))

    lose_once = {"pending": True}

    class UncertainWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if commit_before_lost_receipt and lose_once["pending"]:
                lose_once["pending"] = False
                self.close()
                raise RuntimeError("receipt lost after COMMIT")
            return result

    host = SQLiteWriterHost(partial(UncertainWriter, path, busy_timeout_ms=0))

    def held_write(connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("held writer was not released")
        if not commit_before_lost_receipt:
            raise RuntimeError("write failed before COMMIT")
        return TransactionResult(None, original_write(connection))

    try:
        async with host.exclusive():
            dispatched = host.dispatch("facts", held_write, write_pending=True)
            assert await asyncio.to_thread(started.wait, 5)
            assert queue.admit(newer_fact).discarded == (old_fact.candidate.order,)
            release.set()
            completion = await host.wait(dispatched)
            assert completion.error is not None
            host.settle(dispatched, completion, retained=True)
            queue.retry(leased)
            probe = host.dispatch(
                "facts",
                lambda connection: TransactionResult(
                    probe_cycle_batch(connection, _cycle(1, old_fact)), False
                ),
                write_pending=False,
                retry_failed=True,
            )
            result = await host.wait(probe)
            assert result.error is None
            assert result.value == ("exact" if commit_before_lost_receipt else "absent")
            host.settle(probe, result, retained=False)
            assert queue.pending_orders == (newer_fact.candidate.order,)
            assert queue.stream_losses  # Probe does not erase uncommitted loss metadata.
            next_attempt = queue.lease_through(newer_fact.candidate.order)
            batches = (
                (_cycle(2, newer_fact),)
                if commit_before_lost_receipt
                else (_cycle(1), _cycle(2, newer_fact))
            )
            write = QueueAttemptBatchWrite(
                next_attempt,
                BINDINGS,
                batches,
                prior_cycle=_cycle(1, old_fact),
                prior_status="exact" if commit_before_lost_receipt else "absent",
            )
            followup = host.dispatch(
                "facts",
                lambda connection: TransactionResult(None, write(connection)),
                write_pending=True,
            )
            followup_completion = await host.wait(followup)
            assert followup_completion.error is None
            host.settle(followup, followup_completion, retained=False)
            queue.acknowledge(next_attempt)
            with sqlite3.connect(path) as connection:
                facts = connection.execute(
                    "SELECT cycle_id FROM cycle_facts_v1 ORDER BY cycle_id"
                ).fetchall()
                assert facts == ([(1,), (2,)] if commit_before_lost_receipt else [(2,)])
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,)]
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1,)
    finally:
        release.set()
        await host.aclose()


def test_stream_queue_batch_probe_requires_complete_exact_commit(tmp_path):
    path = tmp_path / "stream-probe.sqlite3"
    _schema(path)
    old, current = _item(1, 1, "old"), _item(2, 1, "current")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old.fact.when, old.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + current.byte_size + marker_bytes
    )
    queue.admit(old)
    queue.admit(current)
    attempt = queue.lease_through(current.candidate.order)
    write = QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1), _cycle(2, current)))
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert (
            writer.run(lambda connection: probe_stream_queue_batch(connection, write)) == "absent"
        )
        assert writer.run(write).changed is True
        assert writer.run(lambda connection: probe_stream_queue_batch(connection, write)) == "exact"
    finally:
        writer.close()

    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM stream_queue_losses_v1")
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        with pytest.raises(ValueError, match="partially"):
            writer.run(lambda connection: probe_stream_queue_batch(connection, write))
    finally:
        writer.close()


@pytest.mark.parametrize("prior_exact", [False, True])
def test_partial_old_cycle_reconciles_without_rewriting_exact_original(tmp_path, prior_exact):
    path = tmp_path / "partial-prior.sqlite3"
    _schema(path)
    first, second, current = (
        _item(1, 1, "first"),
        _item(1, 2, "second"),
        _item(2, 1, "current"),
    )
    marker_bytes = len(
        StreamQueueLoss("state.signal", first.fact.when, first.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + second.byte_size
        + current.byte_size
        + marker_bytes,
    )
    queue.admit(first)
    queue.admit(second)
    queue.admit(current)
    assert queue.pending_orders == (second.candidate.order, current.candidate.order)
    attempt = queue.lease_through(current.candidate.order)
    old_full = _cycle(1, first, second)
    write = QueueAttemptBatchWrite(
        attempt,
        BINDINGS,
        (_cycle(1, second), _cycle(2, current)),
        prior_cycle=old_full,
        prior_status="exact" if prior_exact else "absent",
    )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        if prior_exact:
            assert writer.run(old_full).inserted
        assert (
            writer.run(lambda connection: probe_stream_queue_batch(connection, write)) == "absent"
        )
        assert writer.run(write).changed is True
        assert writer.run(lambda connection: probe_stream_queue_batch(connection, write)) == "exact"
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT cycle_id, ordinal FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
        ).fetchall() == ([(1, 1), (1, 2), (2, 1)] if prior_exact else [(1, 2), (2, 1)])


def test_global_queue_batch_probe_rejects_changed_epoch(tmp_path):
    path = tmp_path / "global-probe.sqlite3"
    _schema(path)
    lost = _item(1, 1, "lost")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    queue.admit(lost)
    attempt = queue.lease_through(lost.candidate.order)
    write = QueueAttemptBatchWrite(attempt, BINDINGS, (_cycle(1),), epoch_id="epoch-1")
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "absent"
        result = writer.run(write)
        assert result.changed is True
        assert result.watermark_due is False
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "exact"
        with pytest.raises(ValueError, match="stream loss"):
            writer.run(lambda connection: probe_stream_queue_batch(connection, write))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET last_lost_at = ?",
            (EvidenceInstant("2026-10-19T10:00:02.000000+00:00"),),
        )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        with pytest.raises(ValueError, match="conflicting global epoch"):
            writer.run(lambda connection: probe_queue_batch(connection, write))
    finally:
        writer.close()


def test_seed_queue_batch_probe_requires_exact_validity_reference(tmp_path):
    path = tmp_path / "seed-probe.sqlite3"
    _schema(path)
    lost = _item(1, 1, "lost")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    queue.admit(lost)
    marker = queue.global_loss
    assert marker is not None
    opening = queue.lease_through(lost.candidate.order)
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(QueueAttemptBatchWrite(opening, BINDINGS, (), epoch_id="epoch-1")).changed
        queue.acknowledge(opening)
        queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 100_000)
        fresh = _item(2, 1, "fresh")
        queue.admit(fresh)
        attempt = queue.lease_through(fresh.candidate.order)
        write = QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (_cycle(2, fresh),),
            seeds=(BaselineSeedWrite("epoch-1", marker, "run", fresh),),
        )
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "absent"
        result = writer.run(write)
        assert result.changed is True
        assert result.metadata_rearm is True
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "exact"
    finally:
        writer.close()

    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM state_baseline_seeds_v1")
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        with pytest.raises(ValueError, match="partially"):
            writer.run(lambda connection: probe_queue_batch(connection, write))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET last_lost_at = ?",
            (EvidenceInstant("2026-10-19T10:00:02.000000+00:00"),),
        )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        with pytest.raises(ValueError, match="stale global invalidation"):
            writer.run(lambda connection: probe_queue_batch(connection, write))
    finally:
        writer.close()


def test_absent_opening_batch_with_seed_has_no_stale_epoch(tmp_path):
    path = tmp_path / "absent-seeded-opening.sqlite3"
    _schema(path)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 600)
    lost = _item(1, 1, "X" * 8000)
    fresh = _item(1, 2, "fresh")
    queue.admit(lost)
    queue.admit(fresh)
    marker = queue.global_loss
    assert marker is not None
    attempt = queue.lease_through(fresh.candidate.order)
    write = QueueAttemptBatchWrite(
        attempt,
        BINDINGS,
        (_cycle(1, fresh),),
        epoch_id="epoch-1",
        seeds=(BaselineSeedWrite("epoch-1", marker, "run", fresh),),
    )
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "absent"
        assert writer.run(write)
        assert writer.run(lambda connection: probe_queue_batch(connection, write)) == "exact"
        assert writer.run(
            lambda connection: baseline_seed_current(connection, fact_identity_key(fresh.fact))
        )
    finally:
        writer.close()


def test_queue_batch_refuses_two_baseline_seeds_for_one_key():
    lost = _item(1, 1, "lost")
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES)
    queue.admit(lost)
    marker = queue.global_loss
    assert marker is not None
    opening = queue.lease_through(lost.candidate.order)
    queue.acknowledge(opening)
    queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    first, second = _item(2, 1, "first"), _item(2, 2, "second")
    queue.admit(first)
    queue.admit(second)
    attempt = queue.lease_through(second.candidate.order)
    with pytest.raises(ValueError, match="one baseline seed per state key"):
        QueueAttemptBatchWrite(
            attempt,
            BINDINGS,
            (_cycle(2, first, second),),
            seeds=(
                BaselineSeedWrite("epoch-1", marker, "run", first),
                BaselineSeedWrite("epoch-1", marker, "run", second),
            ),
        )
