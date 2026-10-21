"""A3 maintenance composes ordered pruning and metadata in one transaction."""

import sqlite3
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
from custom_components.heima.v3.storage.history_maintenance import MaintainHistory
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    ReadEarlyPruningMarkers,
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    ReadSourceAgeGaps,
    SourceAgeGapBoundary,
    SourceAgeGapBoundaryWrite,
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state", "state", "signal", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def decode_value(_type, value):
    return value


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def stage(db):
        prepare_cycle_batch_schema(db)
        prepare_queue_loss_schema(db)
        prepare_global_queue_loss_schema(db)
        prepare_baseline_validity_schema(db)
        prepare_source_age_gap_schema(db)
        prepare_retention_time_floor_schema(db)
        prepare_retention_marker_schema(db)
        LossBindingWrite((STATE,))(db)

    owner.run(stage)
    return owner


def record(owner, second):
    fact = build_house_fact(
        fact_type="signal",
        value=second,
        where=Location("casa"),
        when=at(second),
        source=FactSource("sensor", "sensor.a", correlation_id=f"cycle-{second}"),
        confidence=1,
    ).fact
    owner.run(
        CycleFactBatchWrite(
            "run",
            CycleCommitMarker(second, at(second)),
            (prepare_pending_fact(fact, AppendOrder(second, 1), "state"),),
        )
    )


def maintain(second=10, *, pending=True, limit=1):
    now = format_instant(START + timedelta(days=14, seconds=second))
    return MaintainHistory(
        now,
        (STATE,),
        (RetentionTypeWindow("signal", ()),),
        decode_value,
        pending,
        count_limit=limit,
    )


def gap(owner, gap_id, boundary, second):
    owner.run(
        SourceAgeGapBoundaryWrite(SourceAgeGapBoundary("state", gap_id, boundary, at(second)))
    )


def test_ordered_maintenance_prunes_facts_and_metadata_atomically(tmp_path):
    owner = writer(tmp_path / "history.db")
    for second in (5, 15, 20):
        record(owner, second)
    gap(owner, "old", "opening", 2)
    gap(owner, "old", "closing", 8)
    result = owner.run(maintain())
    assert result.time.deleted_by_type == (("signal", 1),)
    assert result.count[0].deleted == 1
    assert result.global_watermark.deleted == 0
    assert result.source_age_gaps_pruned == 1
    assert owner.run(lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()) == (
        1,
    )
    assert owner.run(ReadEarlyPruningMarkers((STATE,), True)).markers == (("state", at(15)),)
    request = HistoryInterval(at(20), at(25), True, True)
    assert owner.run(ReadSourceAgeGaps(request, (STATE,), True)).metadata_trustworthy


def test_late_metadata_error_rolls_back_fact_deletions(tmp_path):
    path = tmp_path / "history.db"
    owner = writer(path)
    for second in (5, 15, 20):
        record(owner, second)
    gap(owner, "orphan", "closing", 8)
    with pytest.raises(ValueError, match="inconsistent gap"):
        owner.run(maintain())
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (3,)
        assert connection.execute("SELECT count(*) FROM stream_early_pruning_v1").fetchone() == (0,)


def test_pending_source_boundary_skips_only_its_metadata_pruning(tmp_path):
    owner = writer(tmp_path / "history.db")
    record(owner, 5)
    record(owner, 20)
    gap(owner, "old", "opening", 2)
    gap(owner, "old", "closing", 8)
    result = owner.run(maintain(pending=False))
    assert result.time.deleted_by_type == (("signal", 1),)
    assert result.source_age_gaps_pruned == 0
    assert owner.run(
        lambda db: db.execute("SELECT count(*) FROM source_age_gap_boundaries_v1").fetchone()
    ) == (2,)


def test_partial_staged_stream_inventory_is_rejected(tmp_path):
    owner = writer(tmp_path / "history.db")
    extra = LossStreamBinding("event", "event", "signal.event", Location("casa"))
    owner.run(LossBindingWrite((extra,)))
    with pytest.raises(ValueError, match="exact durable stream inventory"):
        owner.run(maintain())


@seed(3145)
@settings(max_examples=10)
@given(st.integers(min_value=6, max_value=19))
def test_property_latest_state_survives_maintenance(cutoff):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "history.db")
        record(owner, 5)
        record(owner, 20)
        owner.run(maintain(cutoff))
        assert owner.run(
            lambda db: db.execute("SELECT cycle_id FROM cycle_facts_v1").fetchall()
        ) == [(20,)]
