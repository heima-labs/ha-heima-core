"""Real SQLite checks for durable ordinary overflow identity and intervals."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location, location_key_json
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding, StreamQueueLoss
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    StreamLossWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

FIRST = "0001-01-01T00:00:00.000000+00:00"
SECOND = "2026-10-16T00:00:00.000000+00:00"
LAST = "9999-12-31T23:59:59.999999+00:00"


def binding(ref="s", kind="state", fact_type="signal", where=None):
    return LossStreamBinding(ref, kind, fact_type, Location("casa") if where is None else where)


def rows(path, table):
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        return tuple(connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3"))


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_queue_loss_schema)
    return result


@pytest.mark.parametrize(
    "candidate,expected",
    [
        (binding(), "replay"),
        (binding("t"), "stream_conflict"),
        (binding(fact_type="other"), "ref_conflict"),
        (binding(kind="event"), "ref_conflict"),
        (binding(where=Location("room", room_id="a")), "ref_conflict"),
        (binding("t", fact_type="other"), "new"),
        (binding("t", kind="event"), "new"),
        (binding("t", where=Location("room", room_id="a")), "new"),
    ],
)
def test_binding_bijection_decision_table(tmp_path, candidate, expected):
    path = tmp_path / "v3.db"
    owner = writer(path)
    assert owner.run(LossBindingWrite((binding(),))) is True
    if expected in ("ref_conflict", "stream_conflict"):
        with pytest.raises(ValueError, match="conflicts"):
            owner.run(LossBindingWrite((candidate,)))
    else:
        assert owner.run(LossBindingWrite((candidate,))) is (expected == "new")
    stored = rows(path, "loss_stream_bindings_v1")
    assert stored[0] == ("s", "state", "signal", location_key_json(Location("casa")))
    assert len(stored) == (2 if expected == "new" else 1)


def test_atomic_binding_and_loss_then_exact_replay_and_extension(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    first = StreamQueueLoss("s", FIRST, SECOND)
    wider = StreamQueueLoss("s", FIRST, LAST)

    def composed(connection):
        return LossBindingWrite((binding(),))(connection), StreamLossWrite((first,))(connection)

    assert owner.run(composed) == (True, True)
    assert owner.run(composed) == (False, False)
    assert owner.run(StreamLossWrite((wider,))) is True
    assert rows(path, "stream_queue_losses_v1") == (
        ("s", FIRST, SECOND),
        ("s", FIRST, LAST),
    )


def test_batch_continues_after_a_replayed_binding(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(LossBindingWrite((binding(),)))
    assert owner.run(LossBindingWrite((binding(), binding("t", fact_type="other")))) is True
    assert len(rows(path, "loss_stream_bindings_v1")) == 2


def test_loss_batch_reports_any_insertion_even_when_last_interval_replays(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(LossBindingWrite((binding(),)))
    old = StreamQueueLoss("s", FIRST, FIRST)
    fresh = StreamQueueLoss("s", SECOND, SECOND)
    owner.run(StreamLossWrite((old,)))
    assert owner.run(StreamLossWrite((fresh, old))) is True
    assert len(rows(path, "stream_queue_losses_v1")) == 2


@pytest.mark.parametrize("first,last", [(FIRST, FIRST), (FIRST, SECOND), (LAST, LAST)])
def test_closed_time_boundaries_round_trip(tmp_path, first, last):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(LossBindingWrite((binding(),)))
    assert owner.run(StreamLossWrite((StreamQueueLoss("s", first, last),))) is True
    assert rows(path, "stream_queue_losses_v1") == (("s", first, last),)


def test_unbound_marker_rolls_back_earlier_rows_and_retry_can_recover(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(LossBindingWrite((binding(),)))
    operation = StreamLossWrite(
        (StreamQueueLoss("s", FIRST, FIRST), StreamQueueLoss("missing", SECOND, SECOND))
    )
    with pytest.raises(ValueError, match="no durable binding"):
        owner.run(operation)
    assert rows(path, "stream_queue_losses_v1") == ()
    fresh = writer(path)
    assert fresh.run(LossBindingWrite((binding("missing", fact_type="other"),))) is True
    assert fresh.run(operation) is True
    assert len(rows(path, "stream_queue_losses_v1")) == 2


def test_binding_conflict_rolls_back_earlier_registration(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(LossBindingWrite((binding(),)))
    with pytest.raises(ValueError, match="conflicts"):
        owner.run(
            LossBindingWrite(
                (binding("fresh", fact_type="other"), binding("s", fact_type="changed"))
            )
        )
    assert len(rows(path, "loss_stream_bindings_v1")) == 1


def test_empty_snapshots_are_noops_and_explicit_transaction_is_required(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    assert owner.run(LossBindingWrite(())) is False
    assert owner.run(StreamLossWrite(())) is False
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            LossBindingWrite((binding(),))(connection)
        with pytest.raises(RuntimeError, match="explicit transaction"):
            StreamLossWrite((StreamQueueLoss("s", FIRST, FIRST),))(connection)


@settings(max_examples=30, deadline=None)
@given(
    st.text(
        st.characters(blacklist_categories=("Cs",), blacklist_characters="\x00"),
        min_size=1,
        max_size=40,
    )
)
def test_property_exact_replay_preserves_one_canonical_binding_and_interval(ref):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "v3.db"
        owner = writer(path)
        identity = binding(ref, where=Location("room", room_id="a" * 9000))
        marker = StreamQueueLoss(ref, FIRST, LAST)
        assert owner.run(LossBindingWrite((identity,))) is True
        assert owner.run(StreamLossWrite((marker,))) is True
        assert owner.run(LossBindingWrite((identity,))) is False
        assert owner.run(StreamLossWrite((marker,))) is False
        assert rows(path, "loss_stream_bindings_v1") == (
            (ref, "state", "signal", location_key_json(identity.where)),
        )
        assert rows(path, "stream_queue_losses_v1") == ((ref, FIRST, LAST),)
        owner.close()
