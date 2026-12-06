"""Real WAL/FULL atomic cycle persistence, exact retry and rollback, L0 §4.1/4.2."""

from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlite3 import IntegrityError, OperationalError, connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.sqlite_clock_gaps import (
    ClockGapBoundaryWrite,
    prepare_clock_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleBatchResult,
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
    probe_cycle_batch,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter


def at(n=0):
    return format_instant(datetime(2026, 10, 16, tzinfo=UTC) + timedelta(seconds=n))


def item(ordinal=1, *, cycle=1, when=0, kind="state", value="on"):
    fact = build_house_fact(
        fact_type="signal",
        value=value,
        where=Location("casa"),
        when=at(when),
        source=FactSource("sensor", "sensor.a", None, None, None, "heima", "origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), kind)


def target_event(*, cycle=1, event_id="e" * 64, phase="decision"):
    fact = build_house_fact(
        fact_type="actuator.target_lifecycle",
        value={"event_id": event_id, "phase": phase},
        where=Location("room", room_id="living"),
        when=at(),
        source=FactSource(
            "reaction",
            "layer5.target_evidence",
            actor_type="heima",
            correlation_id="stable-target-cause",
        ),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, 1), "event")


def batch(items=None, *, cycle=1, run="run-A"):
    return CycleFactBatchWrite(
        run, CycleCommitMarker(cycle, at()), (item(cycle=cycle),) if items is None else items
    )


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_cycle_batch_schema)
    return result


def read(path):
    with closing(connect(path, autocommit=True)) as connection:
        return (
            tuple(
                connection.execute(
                    "SELECT run_id, cycle_id, ordinal, kind, fact_bytes FROM cycle_facts_v1 ORDER BY run_id, cycle_id, ordinal"
                )
            ),
            tuple(
                connection.execute(
                    "SELECT run_id, cycle_id, completed_at FROM cycle_commit_markers_v1 ORDER BY run_id, cycle_id"
                )
            ),
        )


@pytest.mark.parametrize("count", [0, 1, 3])
def test_new_cycle_and_exact_retry_have_explicit_mutation_status(tmp_path, count):
    path = tmp_path / "cycles.db"
    op = batch(tuple(item(n + 1, kind="event" if n % 2 else "state") for n in range(count)))
    db = writer(path)
    try:
        first = db.run(op)
        assert (first.run_id, first.marker, first.inserted) == ("run-A", op.marker, True)
        assert first.count_due_types == ()
        assert first.watermark_due is (count > 0)
        assert first.newly_evictable == ((("signal", at()),) if count == 3 else ())
        assert first.inserted is True
        before = read(path)
        assert len(before[0]) == count and len(before[1]) == 1
        retry = db.run(op)
        assert retry.inserted is False and retry.marker == op.marker
        assert read(path) == before
    finally:
        db.close()


def test_batch_reports_superseded_predecessor_and_exact_replay_leaves_counters(tmp_path):
    db = writer(tmp_path / "cycles.db")
    try:
        first = CycleFactBatchWrite("run-A", CycleCommitMarker(1, at(1)), (item(cycle=1, when=1),))
        assert db.run(first).newly_evictable == ()
        second = CycleFactBatchWrite("run-A", CycleCommitMarker(2, at(3)), (item(cycle=2, when=3),))
        result = db.run(second)
        assert result.newly_evictable == (("signal", at(1)),)
        before = db.run(
            lambda connection: (
                tuple(
                    connection.execute(
                        "SELECT fact_type, record_count, record_bytes FROM fact_type_retention_counters_v1"
                    )
                ),
                connection.execute("SELECT record_bytes FROM fact_store_retention_v1").fetchone(),
            )
        )
        replay = db.run(second)
        assert replay.inserted is False
        assert replay.newly_evictable == () and replay.count_due_types == ()
        assert replay.watermark_due is False
        assert (
            db.run(
                lambda connection: (
                    tuple(
                        connection.execute(
                            "SELECT fact_type, record_count, record_bytes FROM fact_type_retention_counters_v1"
                        )
                    ),
                    connection.execute(
                        "SELECT record_bytes FROM fact_store_retention_v1"
                    ).fetchone(),
                )
            )
            == before
        )
    finally:
        db.close()


def test_batch_reports_first_of_two_new_state_records_as_evictable(tmp_path):
    db = writer(tmp_path / "cycles.db")
    try:
        operation = CycleFactBatchWrite(
            "run-A",
            CycleCommitMarker(1, at(3)),
            (item(1, cycle=1, when=2), item(2, cycle=1, when=3)),
        )
        assert db.run(operation).newly_evictable == (("signal", at(2)),)
    finally:
        db.close()


def test_target_lifecycle_event_id_appends_once_across_cycles_and_rejects_conflict(tmp_path):
    path = tmp_path / "target-once.db"
    db = writer(path)
    try:
        first = batch((target_event(),))
        repeated = batch((target_event(cycle=2),), cycle=2)
        db.run(first)
        db.run(repeated)
        assert db.run(repeated).inserted is False
        facts, markers = read(path)
        assert len(facts) == 1 and len(markers) == 2
        with pytest.raises(ValueError, match="conflicting content"):
            db.run(batch((target_event(cycle=3, phase="closed"),), cycle=3))
        assert read(path) == (facts, markers)
    finally:
        db.close()


def test_read_only_cycle_probe_distinguishes_absent_exact_and_conflict(tmp_path):
    path = tmp_path / "probe.db"
    original = batch()
    db = writer(path)
    try:
        assert db.run(lambda connection: probe_cycle_batch(connection, original)) == "absent"
        db.run(original)
        assert db.run(lambda connection: probe_cycle_batch(connection, original)) == "exact"
        conflicting = batch((item(value="changed"),))
        with pytest.raises(ValueError, match="conflicting"):
            db.run(lambda connection: probe_cycle_batch(connection, conflicting))
    finally:
        db.close()


def test_cycle_probe_rejects_orphan_fact_without_commit_marker(tmp_path):
    path = tmp_path / "orphan-probe.db"
    original = batch()
    db = writer(path)
    try:
        db.run(
            lambda connection: connection.execute(
                "INSERT INTO cycle_facts_v1 (run_id, cycle_id, ordinal, kind, fact_bytes) VALUES (?, ?, ?, ?, ?)",
                ("run-A", 1, 1, "state", original.items[0].encoded),
            ).close()
        )
        with pytest.raises(ValueError, match="conflicting or partial"):
            db.run(lambda connection: probe_cycle_batch(connection, original))
    finally:
        db.close()


def test_preserves_complete_inline_facts_repeated_events_and_all_transitions(tmp_path):
    path = tmp_path / "cycles.db"
    items = (
        item(1, value="on"),
        item(2, value="off"),
        item(3, value="on"),
        item(4, kind="event"),
        item(5, kind="event"),
    )
    op = batch(items)
    assert op.items is items
    assert op.items[0].encoded is items[0].encoded
    db = writer(path)
    try:
        db.run(op)
    finally:
        db.close()
    facts, markers = read(path)
    assert [r[2] for r in facts] == [1, 2, 3, 4, 5]
    assert [r[3] for r in facts] == ["state"] * 3 + ["event"] * 2
    assert [r[4] for r in facts] == [i.encoded for i in items]
    assert markers == (("run-A", 1, at()),)


@pytest.mark.parametrize("failure_point", ["after_facts", "after_marker"])
def test_failed_transaction_leaves_neither_partial_facts_nor_marker(tmp_path, failure_point):
    path = tmp_path / "cycles.db"
    db = writer(path)
    op = batch((item(1), item(2)))
    if failure_point == "after_facts":

        def install(connection):
            connection.execute(
                "CREATE TRIGGER fail_marker BEFORE INSERT ON cycle_commit_markers_v1 BEGIN SELECT RAISE(ABORT, 'marker fault'); END"
            ).close()

        db.run(install)

    def failing(connection):
        result = op(connection)
        assert result.inserted
        raise OperationalError("fault after marker, before COMMIT")

    with pytest.raises((IntegrityError, OperationalError)):
        db.run(op if failure_point == "after_facts" else failing)
    assert read(path) == ((), ())
    # Failed writer is discarded; a fresh worker-owned connection can retry.
    db.close()
    db = writer(path)
    try:
        if failure_point == "after_facts":
            db.run(lambda c: c.execute("DROP TRIGGER fail_marker").close())
        assert db.run(op).inserted
    finally:
        db.close()
    assert len(read(path)[0]) == 2


def test_result_candidate_is_not_visible_to_another_connection_before_commit(tmp_path):
    path = tmp_path / "cycles.db"
    db = writer(path)
    candidates = []

    def operation(connection):
        result = batch()(connection)
        candidates.append(result)
        assert read(path) == ((), ())
        return result

    try:
        result = db.run(operation)
        assert result is candidates[0]
        assert len(read(path)[1]) == 1
    finally:
        db.close()


@pytest.mark.parametrize("change", ["time", "value", "kind", "extra", "missing"])
def test_reusing_cycle_identity_with_different_payload_rolls_back(tmp_path, change):
    path = tmp_path / "cycles.db"
    op = batch()
    db = writer(path)
    db.run(op)
    before = read(path)
    if change == "time":
        other = replace(op, marker=CycleCommitMarker(1, at(1)))
    elif change == "value":
        other = batch((item(value="off"),))
    elif change == "kind":
        other = batch((item(kind="event"),))
    elif change == "extra":
        other = batch((item(), item(2)))
    else:
        other = batch(())
    with pytest.raises(ValueError):
        db.run(other)
    assert read(path) == before
    db.close()


def test_namespace_separates_restarted_cycle_numbers_and_is_bound_as_sql_data(tmp_path):
    path = tmp_path / "cycles.db"
    namespace = "run'); DROP TABLE cycle_facts_v1; --"
    db = writer(path)
    try:
        db.run(batch())
        db.run(batch((item(value="off"),), run=namespace))
    finally:
        db.close()
    facts, markers = read(path)
    assert len(facts) == 2 and len(markers) == 2
    assert {r[0] for r in markers} == {"run-A", namespace}
    reopened = writer(path)
    try:
        assert reopened.run(batch(run=namespace, items=(item(value="off"),))).inserted is False
    finally:
        reopened.close()


def test_unmarked_fact_rows_are_not_silently_repaired_as_a_complete_cycle(tmp_path):
    path = tmp_path / "cycles.db"
    db = writer(path)
    a = item()
    db.run(
        lambda c: c.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?,?,?,?,?)", ("run-A", 1, 1, "state", a.encoded)
        ).close()
    )
    before = read(path)
    with pytest.raises(ValueError):
        db.run(batch())
    assert read(path) == before
    db.close()


def test_can_compose_clock_boundary_and_cycle_atomically(tmp_path):
    path = tmp_path / "cycles.db"
    db = writer(path)
    db.run(prepare_clock_gap_schema)
    gap = ClockGapBoundaryWrite("gap", "opening", at(), True)

    def composed(connection):
        gap(connection)
        return batch()(connection)

    try:
        assert db.run(composed).inserted
    finally:
        db.close()
    with closing(connect(path, autocommit=True)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM clock_gap_boundaries_v1").fetchone() == (1,)
    assert len(read(path)[0]) == len(read(path)[1]) == 1


@pytest.mark.parametrize("op", [prepare_cycle_batch_schema, batch()])
def test_schema_and_batch_require_explicit_transaction(tmp_path, op):
    with closing(connect(tmp_path / "cycles.db", autocommit=True)) as connection:
        with pytest.raises(RuntimeError):
            op(connection)
        assert (
            connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == []
        )


@pytest.mark.parametrize("bad,error", [(2**53, ValueError)])
def test_marker_id_rejects_noninteger_and_noncanonical_numeric_domain(bad, error):
    with pytest.raises(error):
        CycleCommitMarker(bad, at())


def test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded():
    marker = CycleCommitMarker(-2, at())
    assert marker.projection().value == {"cycle_id": -2, "completed_at": at()}
    for value, field in [
        (marker, "cycle_id"),
        (batch(), "run_id"),
        (CycleBatchResult("run", marker, True), "inserted"),
    ]:
        assert not hasattr(value, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(value, field, None)
    with pytest.raises(ValueError):
        CycleCommitMarker(1, "bad")


@pytest.mark.parametrize(
    "change,error",
    [
        ("run_empty", ValueError),
        ("run_size", ValueError),
        ("other_cycle", ValueError),
        ("reversed", ValueError),
        ("duplicate", ValueError),
        ("regressing_when", ValueError),
    ],
)
def test_invalid_operation_rejects_before_sql(change, error):
    op = batch()
    changes = {
        "run_type": {"run_id": True},
        "run_empty": {"run_id": ""},
        "run_size": {"run_id": "x" * 8192},
        "marker_type": {"marker": None},
        "mutable": {"items": [item()]},
        "item_type": {"items": (None,)},
        "other_cycle": {"items": (item(cycle=2),)},
        "reversed": {"items": (item(2), item(1))},
        "duplicate": {"items": (item(), item())},
        "regressing_when": {"items": (item(1, when=1), item(2, when=0))},
    }
    with pytest.raises(error):
        replace(op, **changes[change])


@given(
    st.lists(
        st.tuples(
            st.sampled_from(["state", "event"]),
            st.text(max_size=20).filter(lambda s: not any(0xD800 <= ord(c) <= 0xDFFF for c in s)),
        ),
        max_size=12,
    ),
    st.booleans(),
)
@settings(max_examples=35, deadline=None)
def test_generated_cycles_preserve_order_and_exact_replay_or_rollback(values, abort):
    with TemporaryDirectory(prefix="heima-cycle-property-") as directory:
        path = Path(directory) / "cycles.db"
        db = writer(path)
        items = tuple(item(n + 1, kind=k, value=v) for n, (k, v) in enumerate(values))
        op = batch(items)
        if abort:

            def fail(connection):
                op(connection)
                raise OperationalError("generated failure before COMMIT")

            with pytest.raises(OperationalError):
                db.run(fail)
            assert read(path) == ((), ())
            db.close()
            db = writer(path)
        try:
            assert db.run(op).inserted
            facts, markers = read(path)
            assert [(r[2], r[3], r[4]) for r in facts] == [
                (i.candidate.order.ordinal, i.candidate.kind, i.encoded) for i in items
            ]
            assert markers == (("run-A", 1, at()),)
            assert db.run(op).inserted is False
            assert read(path) == (facts, markers)
        finally:
            db.close()


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_namespace_projection_exact_byte_boundary(offset):
    # Independently spelled canonical envelope, empty namespace hole.
    header = b'{"completed_at":"2026-10-16T00:00:00.000000+00:00","cycle_id":1,"run_id":""}'
    length = 8192 - len(header) + offset
    if offset > 0:
        with pytest.raises(ValueError):
            batch((), run="x" * length)
    else:
        assert batch((), run="x" * length).run_id == "x" * length


def test_composed_clock_and_cycle_failure_rolls_back_both(tmp_path):
    path = tmp_path / "cycles.db"
    db = writer(path)
    db.run(prepare_clock_gap_schema)
    gap = ClockGapBoundaryWrite("gap", "opening", at(), True)

    def operation(connection):
        gap(connection)
        batch()(connection)
        raise OperationalError("fail composed batch")

    with pytest.raises(OperationalError):
        db.run(operation)
    db.close()
    assert read(path) == ((), ())
    with closing(connect(path, autocommit=True)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM clock_gap_boundaries_v1").fetchone() == (0,)
