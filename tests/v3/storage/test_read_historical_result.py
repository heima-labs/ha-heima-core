"""A declared historical read consumes all durable proof in one transaction."""

from dataclasses import replace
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
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.history_record_selection import (
    ReadHistoryRecords,
    prepare_history_query_index,
)
from custom_components.heima.v3.storage.process_interruption_history import (
    ReadProcessInterruptionCoverage,
)
from custom_components.heima.v3.storage.read_clock_gap_coverage import ReadClockGapCoverage
from custom_components.heima.v3.storage.read_continuity_watermark import (
    ReadContinuityWatermarkCoverage,
)
from custom_components.heima.v3.storage.read_global_queue_coverage import ReadGlobalQueueCoverage
from custom_components.heima.v3.storage.read_historical_result import ReadHistoricalResult
from custom_components.heima.v3.storage.read_stream_queue_losses import (
    ReadStreamQueueLossCoverage,
)
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_clock_gaps import prepare_clock_gap_schema
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    ProcessInterruptionOpening,
    prepare_process_interruption_schema,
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
    ReadRetentionTimeFloors,
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    ReadSourceAgeGaps,
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
BINDING = LossStreamBinding("event", "event", "signal.event", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


REQUEST = HistoryInterval(at(10), at(20), True, True)


def staged_read(*, clock_acknowledged=True, watermark_acknowledged=True, bindings=(BINDING,)):
    opening = ProcessInterruptionOpening(1, at(100), True)
    return ReadHistoricalResult(
        REQUEST,
        bindings,
        ReadHistoryRecords(REQUEST, bindings, lambda _type, value: value),
        ReadProcessInterruptionCoverage(
            REQUEST, opening, None, ObservationCoverage("complete", (), None), True
        ),
        ReadContinuityWatermarkCoverage(REQUEST, watermark_acknowledged),
        ReadClockGapCoverage(REQUEST, clock_acknowledged),
        ReadStreamQueueLossCoverage(REQUEST, bindings, True),
        ReadGlobalQueueCoverage(REQUEST, bindings, True),
        ReadSourceAgeGaps(REQUEST, bindings, True),
        ReadRetentionTimeFloors(at(20), (RetentionTypeWindow("signal.event", ()),)),
        ReadEarlyPruningMarkers(bindings, True),
    )


def writer(tmp_path, *, watermark=True):
    owner = SQLiteTransactionWriter(tmp_path / "history.db", busy_timeout_ms=0)

    def stage(connection):
        prepare_cycle_batch_schema(connection)
        prepare_history_query_index(connection)
        prepare_queue_loss_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_global_queue_closure_schema(connection)
        prepare_baseline_validity_schema(connection)
        prepare_process_interruption_schema(connection)
        prepare_clock_gap_schema(connection)
        prepare_continuity_watermark_schema(connection)
        prepare_source_age_gap_schema(connection)
        prepare_retention_time_floor_schema(connection)
        prepare_retention_marker_schema(connection)
        LossBindingWrite((BINDING,))(connection)
        connection.execute(
            "INSERT INTO process_interruptions_v1 (interruption_id, start_at, open_slot) "
            "VALUES (1, ?, 1)",
            (at(100),),
        ).close()
        if watermark:
            connection.execute(
                "INSERT INTO continuity_watermark_v1 (slot, observed_at) VALUES (1, ?)",
                (at(20),),
            ).close()

    owner.run(stage)
    return owner


def event_at(owner, second=12):
    fact = build_house_fact(
        fact_type="signal.event",
        value="pulse",
        where=Location("casa"),
        when=at(second),
        source=FactSource("sensor", "sensor.a", correlation_id=f"cycle-{second}"),
        confidence=1,
    ).fact
    owner.run(
        CycleFactBatchWrite(
            "run",
            CycleCommitMarker(second, at(second)),
            (prepare_pending_fact(fact, AppendOrder(second, 1), "event"),),
        )
    )


def test_complete_event_interval_requires_all_staged_proof(tmp_path):
    owner = writer(tmp_path)
    event_at(owner)
    result = owner.run(staged_read())
    assert [(fact.when, fact.value) for fact in result.records] == [(at(12), "pulse")]
    assert result.retention_coverage == "complete"
    assert result.observation_coverage == ObservationCoverage("complete", (), None)


def test_pending_clock_boundary_fails_closed_even_if_no_gap_row(tmp_path):
    owner = writer(tmp_path)
    event_at(owner)
    result = owner.run(staged_read(clock_acknowledged=False))
    assert len(result.records) == 1
    assert result.retention_coverage == "complete"
    assert result.observation_coverage.reasons == ("continuity_metadata_unknown",)
    assert result.observation_coverage.first_incomplete_at == REQUEST.start


def test_mismatched_required_inventory_is_rejected_before_sql():
    read = staged_read()
    with pytest.raises(ValueError, match="different required streams"):
        replace(read, ordinary_queue=ReadStreamQueueLossCoverage(REQUEST, (), True))


def test_historical_read_requires_explicit_transaction(tmp_path):
    owner = writer(tmp_path)
    connection = owner._connection
    with pytest.raises(RuntimeError, match="explicit transaction"):
        staged_read()(connection)


def test_missing_accounted_watermark_cannot_certify_history(tmp_path):
    owner = writer(tmp_path, watermark=False)
    event_at(owner)
    result = owner.run(staged_read())
    assert result.observation_coverage.reasons == ("continuity_metadata_unknown",)
    assert result.observation_coverage.first_incomplete_at == REQUEST.start


def test_unacknowledged_or_lagging_watermark_is_unknown(tmp_path):
    owner = writer(tmp_path)
    assert owner.run(staged_read(watermark_acknowledged=False)).observation_coverage.reasons == (
        "continuity_metadata_unknown",
    )
    owner.run(
        lambda db: db.execute("UPDATE continuity_watermark_v1 SET observed_at = ?", (at(19),))
    )
    assert owner.run(staged_read()).observation_coverage.reasons == ("continuity_metadata_unknown",)


@seed(3145)
@settings(max_examples=11)
@given(st.integers(min_value=10, max_value=20))
def test_property_committed_event_survives_bounded_read(second):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory))
        event_at(owner, second)
        result = owner.run(staged_read())
        assert [(fact.when, fact.value) for fact in result.records] == [(at(second), "pulse")]
        assert result.retention_coverage == "complete"
        assert result.observation_coverage.status == "complete"
