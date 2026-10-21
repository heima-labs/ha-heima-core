"""Durable source-age boundaries preserve stream scope and uncertain proof."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation_gaps import assess_observation_coverage
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    ReadSourceAgeGaps,
    SourceAgeGapBoundary,
    SourceAgeGapBoundaryWrite,
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
REQUIRED = LossStreamBinding("required", "state", "light.on", Location("casa"))
OTHER = LossStreamBinding("other", "state", "other.on", Location("casa"))
EVENT = LossStreamBinding("event", "event", "light.pulse", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(lambda db: (prepare_queue_loss_schema(db), prepare_source_age_gap_schema(db)))
    writer.run(LossBindingWrite((REQUIRED, OTHER, EVENT)))
    return writer


def boundary(writer, stream, gap, edge, second):
    return writer.run(
        SourceAgeGapBoundaryWrite(SourceAgeGapBoundary(stream, gap, edge, at(second)))
    )


def read(writer, start=10, end=20, bindings=(REQUIRED,), pending=True):
    return writer.run(
        ReadSourceAgeGaps(HistoryInterval(at(start), at(end), True, True), bindings, pending)
    )


def test_closed_open_and_unrelated_gaps_are_stream_scoped(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    boundary(writer, "required", "g1", "opening", 12)
    boundary(writer, "required", "g1", "closing", 15)
    boundary(writer, "other", "g2", "opening", 11)
    evidence = read(writer)
    assert evidence.metadata_trustworthy
    assert len(evidence.gaps) == 1
    assert evidence.gaps[0].interval == HistoryInterval(at(12), at(15), True, False)
    assert assess_observation_coverage(
        HistoryInterval(at(10), at(20), True, True),
        evidence.gaps,
        metadata_trustworthy=evidence.metadata_trustworthy,
    ).first_incomplete_at == at(12)
    boundary(writer, "required", "g3", "opening", 18)
    assert read(writer).gaps[-1].interval == HistoryInterval(at(18), at(20), True, True)


def test_replay_is_exact_and_conflict_fails_closed(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    original = boundary(writer, "required", "g1", "opening", 12)
    assert writer.run(SourceAgeGapBoundaryWrite(original)) == original
    with pytest.raises(ValueError, match="conflicting"):
        boundary(writer, "required", "g1", "opening", 13)


def test_orphan_reversed_pending_and_missing_binding_are_unknown(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    boundary(writer, "required", "orphan", "closing", 15)
    assert not read(writer).metadata_trustworthy
    writer2 = owner(tmp_path / "reversed.db")
    boundary(writer2, "required", "reversed", "opening", 16)
    boundary(writer2, "required", "reversed", "closing", 15)
    assert not read(writer2).metadata_trustworthy
    writer3 = owner(tmp_path / "pending.db")
    assert not read(writer3, pending=False).metadata_trustworthy
    writer3.run(
        lambda db: db.execute("DELETE FROM loss_stream_bindings_v1 WHERE stream_ref = 'required'")
    )
    assert not read(writer3).metadata_trustworthy


def test_event_binding_cannot_own_source_age_gap(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    with pytest.raises(ValueError, match="state-stream"):
        boundary(writer, "event", "g1", "opening", 12)


@seed(3145)
@settings(max_examples=25)
@given(st.integers(min_value=1, max_value=19), st.integers(min_value=1, max_value=19))
def test_property_closed_gap_end_is_exclusive(start, length):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "gaps.db")
        boundary(writer, "required", "g1", "opening", start)
        boundary(writer, "required", "g1", "closing", start + length)
        evidence = read(writer, start, start + length)
        assert evidence.metadata_trustworthy
        assert evidence.gaps[0].interval.include_end is False
        writer.close()


def test_schema_and_reader_require_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "gaps.db", autocommit=True) as db:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            prepare_source_age_gap_schema(db)
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadSourceAgeGaps(HistoryInterval(at(10), at(20), True, True), (), True)(db)
