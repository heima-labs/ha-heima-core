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
from custom_components.heima.v3.contracts.observation_gaps import (
    assess_observation_coverage,
)
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.storage.metadata_retention import StreamMetadataStep
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    RetentionTypeWindow,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    ReadSourceAgeGaps,
    SourceAgeGapBoundary,
    SourceAgeGapBoundaryWrite,
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)

START = datetime(2026, 10, 17, tzinfo=UTC)
REQUIRED = LossStreamBinding("required", "state", "light.on", Location("casa"))
OTHER = LossStreamBinding("other", "state", "other.on", Location("casa"))
EVENT = LossStreamBinding("event", "event", "light.pulse", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        lambda db: (
            prepare_queue_loss_schema(db),
            prepare_source_age_gap_schema(db),
            prepare_global_queue_loss_schema(db),
            prepare_baseline_validity_schema(db),
            prepare_retention_marker_schema(db),
        )
    )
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


def prune(writer, *, at_second=10, pending=True):
    now = format_instant(START + timedelta(days=14, seconds=at_second))
    return writer.run(StreamMetadataStep(now, (RetentionTypeWindow("light.on", ()),))).deleted


@pytest.mark.spec("CA4-235/S6")
def test_closed_gap_pruned_at_supported_floor_and_old_read_is_unknown(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    boundary(writer, "required", "old", "opening", 2)
    boundary(writer, "required", "old", "closing", 10)
    boundary(writer, "required", "new", "opening", 11)
    boundary(writer, "required", "new", "closing", 15)
    boundary(writer, "other", "kept", "opening", 3)
    boundary(writer, "other", "kept", "closing", 5)
    retained_read = read(writer, 11, 20)
    assert prune(writer, at_second=11) == 1
    assert prune(writer) == 0
    assert not read(writer, 2, 5).metadata_trustworthy
    assert read(writer, 11, 20).metadata_trustworthy
    current_read = read(writer, 11, 20)
    interval = HistoryInterval(at(11), at(20), True, True)
    assert assess_observation_coverage(
        interval, current_read.gaps, metadata_trustworthy=current_read.metadata_trustworthy
    ) == assess_observation_coverage(
        interval, retained_read.gaps, metadata_trustworthy=retained_read.metadata_trustworthy
    )
    assert [gap.interval.start for gap in read(writer, 11, 20).gaps] == [at(11)]
    assert len(read(writer, 2, 5, bindings=(OTHER,)).gaps) == 1
    assert writer.run(
        lambda db: db.execute(
            "SELECT pruned_through FROM source_age_gap_pruning_floor_v1 WHERE stream_ref = 'required'"
        ).fetchone()
    ) == (at(11),)


def test_open_gap_and_pending_acknowledgement_block_pruning(tmp_path):
    writer = owner(tmp_path / "gaps.db")
    boundary(writer, "required", "open", "opening", 2)
    assert prune(writer) == 0
    assert len(read(writer, 10, 20).gaps) == 1
    assert prune(writer, pending=False) == 0


def test_pruned_floor_survives_restart_and_longer_retention_declaration(tmp_path):
    path = tmp_path / "gaps.db"
    writer = owner(path)
    boundary(writer, "required", "old", "opening", 2)
    boundary(writer, "required", "old", "closing", 5)
    assert prune(writer) == 1
    writer.close()
    restarted = owner(path)
    longer = format_instant(START + timedelta(days=14, seconds=10))
    assert (
        restarted.run(
            StreamMetadataStep(
                longer,
                (RetentionTypeWindow("light.on", (Window(30 * 24 * 60 * 60),)),),
            )
        ).deleted
        == 0
    )
    assert not read(restarted, 2, 5).metadata_trustworthy
    assert read(restarted, 10, 20).metadata_trustworthy


@seed(3145)
@settings(max_examples=16)
@given(st.integers(min_value=1, max_value=10))
def test_property_closed_gap_through_floor_is_pruned(end):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "gaps.db")
        boundary(writer, "required", "g1", "opening", 0)
        boundary(writer, "required", "g1", "closing", end)
        assert prune(writer, at_second=11) == 1
        assert not read(writer, 0, end).metadata_trustworthy
