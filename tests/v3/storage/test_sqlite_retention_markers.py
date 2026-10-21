"""Early pruning markers are durable, monotonic and stream scoped."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    EarlyPruningMarker,
    EarlyPruningWrite,
    ReadEarlyPruningMarkers,
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state", "state", "light.on", Location("casa"))
EVENT = LossStreamBinding("event", "event", "light.pulse", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(lambda db: (prepare_queue_loss_schema(db), prepare_retention_marker_schema(db)))
    writer.run(LossBindingWrite((STATE, EVENT)))
    return writer


def write(writer, *markers):
    writer.run(EarlyPruningWrite(tuple(EarlyPruningMarker(ref, at(when)) for ref, when in markers)))


def read(writer, trusted=True):
    return writer.run(ReadEarlyPruningMarkers((STATE, EVENT), trusted))


def test_markers_use_evicted_instant_and_never_move_backwards(tmp_path):
    writer = owner(tmp_path / "retention.db")
    write(writer, ("state", 12), ("event", 9))
    write(writer, ("state", 5), ("event", 15))
    assert read(writer).markers == (("state", at(12)), ("event", at(15)))
    write(writer, ("state", 12))
    evidence = read(writer)
    assert evidence.metadata_trustworthy
    assert evidence.markers == (("state", at(12)), ("event", at(15)))


def test_absent_marker_is_distinct_from_unknown_floor_or_binding(tmp_path):
    writer = owner(tmp_path / "retention.db")
    assert read(writer).markers == (("state", None), ("event", None))
    assert not read(writer, trusted=False).metadata_trustworthy
    writer.run(
        lambda db: db.execute("DELETE FROM loss_stream_bindings_v1 WHERE stream_ref = 'state'")
    )
    assert not read(writer).metadata_trustworthy


def test_unbound_stream_cannot_record_early_pruning(tmp_path):
    writer = owner(tmp_path / "retention.db")
    with pytest.raises(ValueError, match="no durable stream binding"):
        write(writer, ("missing", 7))


@seed(3145)
@settings(max_examples=30)
@given(st.lists(st.integers(min_value=1, max_value=100), min_size=1, max_size=8))
def test_property_replayed_evictions_keep_latest_evicted_fact_time(instants):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "retention.db")
        for instant in instants:
            write(writer, ("state", instant))
        assert read(writer).markers[0] == ("state", at(max(instants)))
        writer.close()


def test_schema_and_read_require_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "retention.db", autocommit=True) as db:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            prepare_retention_marker_schema(db)
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadEarlyPruningMarkers((), True)(db)
