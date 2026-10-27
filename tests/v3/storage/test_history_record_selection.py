"""Committed durable stream queries preserve predecessor and append order."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.history_record_selection import (
    ReadHistoryRecords,
    prepare_history_query_index,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state", "state", "signal", Location("casa"))
EVENT = LossStreamBinding("event", "event", "signal.event", Location("casa"))
OTHER = LossStreamBinding("other", "state", "signal", Location("room", room_id="other"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def writer(path, *, index=True):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def schema(connection):
        prepare_cycle_batch_schema(connection)
        if index:
            prepare_history_query_index(connection)

    owner.run(schema)
    return owner


def item(*, cycle, ordinal, kind="state", value=True, where=None, when=None):
    fact = build_house_fact(
        fact_type="signal" if kind == "state" else "signal.event",
        value=value,
        where=Location("casa") if where is None else where,
        when=at(cycle) if when is None else at(when),
        source=FactSource("sensor", "sensor.a", correlation_id=f"cycle-{cycle}"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), kind)


def batch(owner, cycle, *items, completed_at=None):
    owner.run(
        CycleFactBatchWrite(
            "run",
            CycleCommitMarker(cycle, at(cycle) if completed_at is None else at(completed_at)),
            tuple(items),
        )
    )


def test_history_selects_earlier_fact_with_later_completion_marker(tmp_path):
    owner = writer(tmp_path / "multi-instant.db")
    batch(owner, 10, item(cycle=10, ordinal=1, when=10.5), completed_at=11)
    (selected,) = read(owner, 10, 11)
    assert [row.fact.when for row in selected.records] == [at(10.5)]


def test_history_rejects_fact_after_its_completion_marker(tmp_path):
    owner = writer(tmp_path / "future-fact.db")
    batch(owner, 10, item(cycle=10, ordinal=1, when=11), completed_at=10)
    with pytest.raises(ValueError, match="cycle marker"):
        read(owner, 10, 11)


@seed(3145)
@settings(max_examples=12, deadline=None)
@given(st.integers(min_value=0, max_value=6))
def test_property_later_completion_keeps_fact_at_its_own_instant(delay):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "multi-instant-property.db")
        batch(owner, 10, item(cycle=10, ordinal=1, kind="event"), completed_at=10 + delay)
        (selected,) = read(owner, 10, 16, (EVENT,))
        assert [row.fact.when for row in selected.records] == [at(10)]
        owner.close()


def read(owner, start, end, bindings=(STATE,), *, include_start=True, include_end=True):
    request = HistoryInterval(at(start), at(end), include_start, include_end)
    return owner.run(ReadHistoryRecords(request, bindings, lambda _type, value: value))


def test_state_predecessor_is_latest_at_start_and_changes_keep_append_order(tmp_path):
    owner = writer(tmp_path / "history.db")
    batch(owner, 5, item(cycle=5, ordinal=1, value="old"))
    batch(
        owner,
        10,
        item(cycle=10, ordinal=1, value="on"),
        item(cycle=10, ordinal=2, value="off"),
        item(cycle=10, ordinal=3, kind="event", value="pulse"),
    )
    batch(owner, 15, item(cycle=15, ordinal=1, value="new"))
    state, event = read(owner, 10, 15, (STATE, EVENT))
    assert state.predecessor.fact.value == "off"
    assert state.predecessor.order == AppendOrder(10, 2)
    assert [row.fact.value for row in state.records] == ["new"]
    assert [row.fact.value for row in event.records] == ["pulse"]
    assert event.predecessor is None
    assert read(owner, 10, 15, (EVENT,), include_start=False)[0].records == ()
    assert read(owner, 10, 15, (STATE,), include_end=False)[0].records == ()


def test_stream_identity_and_missing_predecessor_are_explicit(tmp_path):
    owner = writer(tmp_path / "history.db")
    batch(owner, 10, item(cycle=10, ordinal=1))
    selected = read(owner, 1, 20, (STATE, OTHER, STATE))
    assert len(selected) == 2
    assert selected[0].predecessor is None
    assert [row.fact.when for row in selected[0].records] == [at(10)]
    assert selected[1].records == ()
    assert selected[1].predecessor is None


def test_index_staging_includes_preexisting_committed_facts(tmp_path):
    path = tmp_path / "history.db"
    owner = writer(path, index=False)
    batch(owner, 5, item(cycle=5, ordinal=1))
    owner.run(prepare_history_query_index)
    assert read(owner, 10, 20)[0].predecessor.fact.when == at(5)
    # SQLite may prefer a table scan for this one-row fixture; force the index
    # here to verify that its expression matches the historical predicate.
    plan = owner.run(
        lambda connection: tuple(
            connection.execute(
                """EXPLAIN QUERY PLAN SELECT cycle_id FROM cycle_facts_v1
                   INDEXED BY cycle_facts_history_lookup_v1
                   WHERE kind = ?
                     AND json_extract(fact_bytes, '$.fact.fact_type') = ?
                     AND json_extract(fact_bytes, '$.fact.where') = ?
                     AND json_extract(fact_bytes, '$.fact.when') <= ?""",
                (
                    "state",
                    "signal",
                    '{"room_id":null,"room_ids":null,"scope":"casa","zone_id":null}',
                    at(10),
                ),
            )
        )
    )
    assert any("cycle_facts_history_lookup_v1" in row[3] for row in plan), plan


def test_orphan_fact_and_mismatched_cycle_marker_fail_closed(tmp_path):
    owner = writer(tmp_path / "history.db")
    batch(owner, 5, item(cycle=5, ordinal=1))
    owner.run(
        lambda connection: connection.execute(
            "UPDATE cycle_commit_markers_v1 SET completed_at = ?", (at(4),)
        )
    )
    with pytest.raises(ValueError, match="cycle marker"):
        read(owner, 5, 10)
    orphan_owner = writer(tmp_path / "orphan.db")
    batch(orphan_owner, 5, item(cycle=5, ordinal=1))
    orphan_owner.run(
        lambda connection: connection.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("orphan", 20, 1, "event", item(cycle=20, ordinal=1, kind="event").encoded),
        )
    )
    with pytest.raises(ValueError, match="Unmarked"):
        read(orphan_owner, 5, 10)


@seed(3145)
@settings(max_examples=25)
@given(st.integers(min_value=1, max_value=10))
def test_property_equal_instant_predecessor_is_last_append(count):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "history.db")
        batch(owner, 10, *(item(cycle=10, ordinal=i, value=i) for i in range(1, count + 1)))
        selected = read(owner, 10, 10)[0]
        assert selected.predecessor.fact.value == count
        assert selected.predecessor.order == AppendOrder(10, count)
        assert selected.records == ()
        owner.close()


def test_reader_requires_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "history.db", autocommit=True) as connection:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadHistoryRecords(HistoryInterval(at(1), at(2), True, True), (), lambda _, x: x)(
                connection
            )
