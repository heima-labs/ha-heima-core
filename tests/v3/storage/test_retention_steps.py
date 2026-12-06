"""CA4-234 indexed retention and durable aggregate behavior on real SQLite."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage import indexed_retention
from custom_components.heima.v3.storage.global_retention_watermark import fact_store_bytes
from custom_components.heima.v3.storage.history_record_selection import prepare_history_query_index
from custom_components.heima.v3.storage.retention_due import (
    earliest_evictable_instants,
    read_retention_due,
)
from custom_components.heima.v3.storage.retention_steps import (
    CountRetentionStep,
    TimeRetentionStep,
    WatermarkRetentionStep,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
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
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
STREAMS = (
    LossStreamBinding("state.a", "state", "signal", Location("room", room_id="a")),
    LossStreamBinding("state.b", "state", "signal", Location("room", room_id="b")),
    LossStreamBinding("event.a", "event", "alarm", Location("room", room_id="a")),
    LossStreamBinding("event.b", "event", "alarm", Location("room", room_id="b")),
    LossStreamBinding("event.warning", "event", "warning", Location("room", room_id="a")),
    LossStreamBinding("state.warning.a", "state", "warning", Location("room", room_id="a")),
    LossStreamBinding("state.warning.b", "state", "warning", Location("room", room_id="b")),
)


def at(seconds: int) -> str:
    return format_instant(START + timedelta(seconds=seconds))


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def stage(db):
        prepare_cycle_batch_schema(db)
        prepare_history_query_index(db)
        prepare_queue_loss_schema(db)
        prepare_retention_marker_schema(db)
        prepare_retention_time_floor_schema(db)
        LossBindingWrite(STREAMS)(db)

    owner.run(stage)
    return owner


def record(owner, cycle: int, stream: LossStreamBinding, *, payload: str = "x"):
    fact = build_house_fact(
        fact_type=stream.fact_type,
        where=stream.where,
        value=payload,
        when=at(cycle),
        source=FactSource("sensor", "sensor.a", correlation_id=f"c-{cycle}"),
        confidence=1,
    ).fact
    prepared = prepare_pending_fact(fact, AppendOrder(cycle, 1), stream.kind)
    return owner.run(CycleFactBatchWrite("run", CycleCommitMarker(cycle, at(cycle)), (prepared,)))


def counters(db):
    return (
        tuple(
            db.execute(
                "SELECT fact_type, record_count, record_bytes FROM fact_type_retention_counters_v1 ORDER BY fact_type"
            )
        ),
        db.execute(
            "SELECT record_bytes, measured_footprint, measured_record_bytes FROM fact_store_retention_v1"
        ).fetchone(),
    )


@pytest.mark.spec("CA4-234/S6")
def test_stable_state_does_not_set_deadline_but_event_does(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        assert (
            owner.run(
                lambda db: earliest_evictable_instants(db, (RetentionTypeWindow("signal", ()),))
            )
            == ()
        )
        assert record(owner, 2, STREAMS[2]).newly_evictable == (("alarm", at(2)),)
        due = owner.run(
            lambda db: earliest_evictable_instants(
                db, (RetentionTypeWindow("signal", ()), RetentionTypeWindow("alarm", ()))
            )
        )
        assert due == (("alarm", format_instant(START + timedelta(days=14, seconds=2))),)
        assert (
            owner.run(
                TimeRetentionStep(
                    format_instant(START + timedelta(days=15)), (RetentionTypeWindow("signal", ()),)
                )
            ).deleted
            == 0
        )
        assert (
            owner.run(
                TimeRetentionStep(
                    format_instant(START + timedelta(days=15)), (RetentionTypeWindow("alarm", ()),)
                )
            ).deleted
            == 1
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_count_step_deletes_oldest_one_stream_and_updates_marker(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        record(owner, 2, STREAMS[1])
        record(owner, 3, STREAMS[0])
        record(owner, 4, STREAMS[1])
        record(owner, 5, STREAMS[2])
        assert owner.run(lambda db: read_retention_due(db, count_limit=2)).count_types == (
            "signal",
        )
        first = owner.run(CountRetentionStep(2))
        assert (first.stream_ref, first.deleted, first.latest_evicted_when) == ("state.a", 1, at(1))
        second = owner.run(CountRetentionStep(2))
        assert (second.stream_ref, second.deleted, second.latest_evicted_when) == (
            "state.b",
            1,
            at(2),
        )
        assert owner.run(lambda db: read_retention_due(db, count_limit=2)).count_types == ()
        types, store = owner.run(counters)
        assert [(name, count) for name, count, _ in types] == [("alarm", 1), ("signal", 2)]
        assert store[0] == sum(size for _, _, size in types)
        assert owner.run(
            lambda db: tuple(
                db.execute(
                    "SELECT stream_ref, last_early_pruning_at FROM stream_early_pruning_v1 ORDER BY stream_ref"
                )
            )
        ) == (("state.a", at(1)), ("state.b", at(2)))
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_count_step_deletes_multiple_records_of_one_stream(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle in range(1, 5):
            record(owner, cycle, STREAMS[2])
        result = owner.run(CountRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            3,
            at(3),
        )
        assert owner.run(
            lambda db: db.execute(
                "SELECT last_early_pruning_at FROM stream_early_pruning_v1"
            ).fetchone()
        ) == (at(3),)
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_count_step_bounds_stream_head_queries(tmp_path, monkeypatch):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle, stream in enumerate((STREAMS[2], STREAMS[2], STREAMS[2], STREAMS[3]), 1):
            record(owner, cycle, stream)
        calls = 0
        original = indexed_retention._first_stream_row

        def counted(*args, **kwargs):
            nonlocal calls
            calls += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(indexed_retention, "_first_stream_row", counted)
        result = owner.run(CountRetentionStep(1))
        assert result.deleted == 3
        assert calls <= 2 + result.deleted
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_count_step_stops_at_same_type_competing_head(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle, stream in enumerate(
            (STREAMS[2], STREAMS[2], STREAMS[3], STREAMS[2], STREAMS[3]), 1
        ):
            record(owner, cycle, stream)
        result = owner.run(CountRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            2,
            at(2),
        )
        assert owner.run(
            lambda db: db.execute(
                "SELECT record_count FROM fact_type_retention_counters_v1 WHERE fact_type = 'alarm'"
            ).fetchone()
        ) == (3,)
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_count_step_keeps_earlier_binding_as_competitor(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[3])
        record(owner, 3, STREAMS[2])
        record(owner, 4, STREAMS[3])
        result = owner.run(CountRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.b",
            1,
            at(1),
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S6")
def test_time_step_deletes_all_expired_records_of_one_stream(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle in range(1, 4):
            record(owner, cycle, STREAMS[2])
        now = format_instant(START + timedelta(days=14, seconds=4))
        result = owner.run(TimeRetentionStep(now, (RetentionTypeWindow("alarm", ()),)))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            3,
            at(3),
        )
        assert owner.run(
            lambda db: db.execute("SELECT last_cutoff FROM fact_type_time_pruning_v1").fetchone()
        ) == (at(4),)
        assert owner.run(
            lambda db: db.execute("SELECT record_bytes FROM fact_store_retention_v1").fetchone()
        ) == (0,)
    finally:
        owner.close()


def test_time_step_keeps_record_at_cutoff_and_uses_stream_order(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[4])
        record(owner, 2, STREAMS[2])
        record(owner, 3, STREAMS[2])
        now = format_instant(START + timedelta(days=14, seconds=3))
        windows = (RetentionTypeWindow("alarm", ()), RetentionTypeWindow("warning", ()))
        first = owner.run(TimeRetentionStep(now, windows))
        assert (
            first.stream_ref,
            first.deleted,
            first.latest_evicted_when,
            first.limit_exceeded,
        ) == ("event.a", 1, at(2), False)
        second = owner.run(TimeRetentionStep(now, windows, first.stream_ref))
        assert (
            second.stream_ref,
            second.deleted,
            second.latest_evicted_when,
            second.limit_exceeded,
        ) == (
            "event.warning",
            1,
            at(1),
            False,
        )
        empty = owner.run(TimeRetentionStep(now, windows, second.stream_ref))
        assert (
            empty.stream_ref,
            empty.deleted,
            empty.latest_evicted_when,
            empty.limit_exceeded,
        ) == (None, 0, None, False)
        assert owner.run(
            lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()
        ) == (1,)
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S6")
def test_time_step_cursor_visits_each_stream_once(tmp_path, monkeypatch):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle, stream in enumerate((STREAMS[2], STREAMS[3], STREAMS[4]), 1):
            record(owner, cycle, stream)
        calls = 0
        original = indexed_retention._first_stream_row

        def counted(*args, **kwargs):
            nonlocal calls
            calls += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(indexed_retention, "_first_stream_row", counted)
        now = format_instant(START + timedelta(days=14, seconds=4))
        windows = (RetentionTypeWindow("alarm", ()), RetentionTypeWindow("warning", ()))
        cursor = None
        visited = []
        deleted = 0
        for _ in range(4):
            result = owner.run(TimeRetentionStep(now, windows, cursor))
            visited.append(result.stream_ref)
            deleted += result.deleted
            cursor = result.stream_ref
        assert visited == ["event.a", "event.b", "event.warning", None]
        assert calls <= 5 + deleted  # Five bindings of the requested types.
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S6")
def test_time_step_skips_earlier_stream_at_cutoff(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 2, STREAMS[3])
        record(owner, 3, STREAMS[2])
        now = format_instant(START + timedelta(days=14, seconds=3))
        result = owner.run(TimeRetentionStep(now, (RetentionTypeWindow("alarm", ()),)))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.b",
            1,
            at(2),
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S6")
def test_time_step_does_not_wrap_before_cursor(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        now = format_instant(START + timedelta(days=14, seconds=2))
        windows = (RetentionTypeWindow("alarm", ()),)
        end = owner.run(TimeRetentionStep(now, windows, "event.b"))
        assert (end.stream_ref, end.deleted) == (None, 0)
        new_pass = owner.run(TimeRetentionStep(now, windows))
        assert (new_pass.stream_ref, new_pass.deleted) == ("event.a", 1)
    finally:
        owner.close()


def test_count_step_reports_protected_only_over_ceiling(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        record(owner, 2, STREAMS[1])
        result = owner.run(CountRetentionStep(1))
        assert (
            result.stream_ref,
            result.deleted,
            result.latest_evicted_when,
            result.limit_exceeded,
        ) == (None, 0, None, True)
    finally:
        owner.close()


def test_count_step_reports_protected_remainder_after_deletion(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        record(owner, 2, STREAMS[0])
        record(owner, 3, STREAMS[1])
        result = owner.run(CountRetentionStep(1))
        assert (
            result.stream_ref,
            result.deleted,
            result.latest_evicted_when,
            result.limit_exceeded,
        ) == ("state.a", 1, at(1), True)
    finally:
        owner.close()


def test_count_step_skips_protected_due_type_after_finding_evictable_type(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[5])
        record(owner, 2, STREAMS[6])
        record(owner, 3, STREAMS[2])
        record(owner, 4, STREAMS[2])
        result = owner.run(CountRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.limit_exceeded) == ("event.a", 1, True)
    finally:
        owner.close()


def test_batch_uses_oldest_superseded_predecessor_across_state_streams(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        record(owner, 2, STREAMS[1])
        items = []
        for ordinal, (stream, when) in enumerate(((STREAMS[0], 4), (STREAMS[1], 5)), 1):
            fact = build_house_fact(
                fact_type=stream.fact_type,
                where=stream.where,
                value="new",
                when=at(when),
                source=FactSource("sensor", "sensor.a", correlation_id=f"new-{ordinal}"),
                confidence=1,
            ).fact
            items.append(prepare_pending_fact(fact, AppendOrder(6, ordinal), "state"))
        result = owner.run(CycleFactBatchWrite("run", CycleCommitMarker(6, at(5)), tuple(items)))
        assert result.newly_evictable == (("signal", at(1)),)
    finally:
        owner.close()


def test_count_step_ignores_older_type_not_over_ceiling(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[4])
        record(owner, 2, STREAMS[2])
        record(owner, 3, STREAMS[2])
        result = owner.run(CountRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            1,
            at(2),
        )
        assert owner.run(
            lambda db: db.execute(
                "SELECT record_count FROM fact_type_retention_counters_v1 WHERE fact_type = 'warning'"
            ).fetchone()
        ) == (1,)
    finally:
        owner.close()


def test_count_step_keeps_deleting_due_type_when_another_type_is_older(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[4])
        for cycle in range(2, 5):
            record(owner, cycle, STREAMS[2])
        result = owner.run(CountRetentionStep(1))
        assert (
            result.stream_ref,
            result.deleted,
            result.latest_evicted_when,
            result.limit_exceeded,
        ) == ("event.a", 2, at(3), False)
    finally:
        owner.close()


@settings(max_examples=20, deadline=None)
@given(n=st.integers(min_value=2, max_value=12), limit=st.integers(min_value=1, max_value=11))
def test_count_step_preserves_counter_recount_for_event_stream(n, limit):
    if limit >= n:
        return
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "history.db")
        try:
            for cycle in range(1, n + 1):
                record(owner, cycle, STREAMS[2])
            owner.run(CountRetentionStep(limit))
            types, store = owner.run(counters)
            actual = owner.run(
                lambda db: db.execute(
                    "SELECT COUNT(*), coalesce(SUM(length(fact_bytes)), 0) FROM cycle_facts_v1"
                ).fetchone()
            )
            assert (types[0][1], types[0][2], store[0]) == (actual[0], actual[1], actual[1])
            assert actual[0] == limit
        finally:
            owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_zero_bytes_not_due_then_measure_and_keep_ratio_after_eviction(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        assert owner.run(lambda db: read_retention_due(db, watermark_bytes=1)).watermark is False
        assert owner.run(lambda db: counters(db)[1]) == (0, None, None)
        empty = owner.run(WatermarkRetentionStep(1))
        assert (
            empty.stream_ref,
            empty.deleted,
            empty.latest_evicted_when,
            empty.limit_exceeded,
        ) == (None, 0, None, False)
        assert owner.run(lambda db: counters(db)[1]) == (0, None, None)
        record(owner, 1, STREAMS[2])
        assert owner.run(lambda db: read_retention_due(db, watermark_bytes=1)).watermark is True
        result = owner.run(WatermarkRetentionStep(1))
        assert result.deleted == 1
        current, footprint, measured = owner.run(lambda db: counters(db)[1])
        assert current == 0 and footprint is not None and measured is not None and measured > 0
        assert owner.run(lambda db: read_retention_due(db, watermark_bytes=1)).watermark is False
    finally:
        owner.close()


def test_stored_measurement_ratio_remains_valid_after_partial_eviction(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        record(owner, 2, STREAMS[2])
        assert owner.run(lambda db: read_retention_due(db)).watermark is True
        assert owner.run(WatermarkRetentionStep()).deleted == 0
        before, footprint, measured = owner.run(lambda db: counters(db)[1])
        assert before == measured and footprint is not None and measured is not None
        assert owner.run(lambda db: read_retention_due(db)).watermark is False
        assert owner.run(CountRetentionStep(1)).deleted == 1
        after, stored_footprint, stored_measured = owner.run(lambda db: counters(db)[1])
        assert 0 < after < before
        assert (stored_footprint, stored_measured) == (footprint, measured)
        assert footprint * after < footprint * measured
        assert owner.run(lambda db: read_retention_due(db)).watermark is False
    finally:
        owner.close()


def test_new_watermark_round_refreshes_stored_measurement(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        assert owner.run(WatermarkRetentionStep()).deleted == 0
        first = owner.run(lambda db: counters(db)[1])
        record(owner, 2, STREAMS[2])
        assert owner.run(WatermarkRetentionStep()).deleted == 0
        second = owner.run(lambda db: counters(db)[1])
        assert first[2] == first[0] and second[2] == second[0] and second[2] > first[2]
    finally:
        owner.close()


def test_watermark_measurement_at_exact_limit_does_not_evict(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        measured_footprint = owner.run(fact_store_bytes)
        result = owner.run(WatermarkRetentionStep(measured_footprint))
        assert (
            result.stream_ref,
            result.deleted,
            result.latest_evicted_when,
            result.limit_exceeded,
        ) == (None, 0, None, False)
        assert (
            owner.run(
                lambda db: read_retention_due(db, watermark_bytes=measured_footprint)
            ).watermark
            is True
        )
        assert owner.run(
            lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()
        ) == (1,)
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_watermark_step_deletes_multiple_records_in_one_stream(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle in range(1, 4):
            record(owner, cycle, STREAMS[2])
        result = owner.run(WatermarkRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            3,
            at(3),
        )
        assert owner.run(
            lambda db: db.execute(
                "SELECT last_early_pruning_at FROM stream_early_pruning_v1"
            ).fetchone()
        ) == (at(3),)
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_watermark_step_bounds_stream_head_queries(tmp_path, monkeypatch):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle, stream in enumerate((STREAMS[2], STREAMS[2], STREAMS[2], STREAMS[4]), 1):
            record(owner, cycle, stream)
        calls = 0
        original = indexed_retention._first_stream_row

        def counted(*args, **kwargs):
            nonlocal calls
            calls += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(indexed_retention, "_first_stream_row", counted)
        result = owner.run(WatermarkRetentionStep(1))
        assert result.deleted == 3
        assert calls <= len(STREAMS) + result.deleted
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_watermark_step_stops_at_other_type_competing_head(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        for cycle, stream in enumerate((STREAMS[2], STREAMS[2], STREAMS[4], STREAMS[2]), 1):
            record(owner, cycle, stream)
        result = owner.run(WatermarkRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.a",
            2,
            at(2),
        )
        assert result.limit_exceeded
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_watermark_step_keeps_earlier_binding_as_competitor(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[4])
        record(owner, 3, STREAMS[2])
        record(owner, 4, STREAMS[4])
        result = owner.run(WatermarkRetentionStep(1))
        assert (result.stream_ref, result.deleted, result.latest_evicted_when) == (
            "event.warning",
            1,
            at(1),
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_protected_latest_state_above_watermark_stops_without_deletion(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[0])
        result = owner.run(WatermarkRetentionStep(1))
        assert (
            result.stream_ref,
            result.deleted,
            result.latest_evicted_when,
            result.limit_exceeded,
        ) == (None, 0, None, True)
        assert (
            owner.run(lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()[0])
            == 1
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S5")
def test_watermark_steps_evict_global_oldest_across_event_streams(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        record(owner, 2, STREAMS[3])
        record(owner, 3, STREAMS[0])
        first = owner.run(WatermarkRetentionStep(1))
        assert (first.stream_ref, first.deleted, first.limit_exceeded) == ("event.a", 1, True)
        measurement = owner.run(lambda db: counters(db)[1][2])
        second = owner.run(WatermarkRetentionStep(1, measure=False))
        assert (second.stream_ref, second.deleted, second.limit_exceeded) == ("event.b", 1, True)
        assert owner.run(lambda db: counters(db)[1][2]) == measurement
        third = owner.run(WatermarkRetentionStep(1, measure=False))
        assert third.deleted == 0 and third.limit_exceeded
        assert (
            owner.run(lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()[0])
            == 1
        )
    finally:
        owner.close()


def test_indexed_queries_never_call_fact_value_decoder(tmp_path, monkeypatch):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        import custom_components.heima.v3.storage.queued_fact_codec as codec

        def fail(*_args, **_kwargs):
            raise AssertionError("fact value decoded")

        monkeypatch.setattr(codec, "decode_queued_fact", fail)
        assert owner.run(
            lambda db: earliest_evictable_instants(db, (RetentionTypeWindow("alarm", ()),))
        )
        assert owner.run(CountRetentionStep(1)).deleted == 0
        assert (
            owner.run(
                TimeRetentionStep(
                    format_instant(START + timedelta(days=15)), (RetentionTypeWindow("alarm", ()),)
                )
            ).deleted
            == 1
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S4")
def test_batch_crossing_default_ceiling_reports_type_due(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        stream = STREAMS[2]
        fact = build_house_fact(
            fact_type=stream.fact_type,
            where=stream.where,
            value="x",
            when=at(1),
            source=FactSource("sensor", "sensor.a", correlation_id="bulk"),
            confidence=1,
        ).fact
        items = tuple(
            prepare_pending_fact(fact, AppendOrder(1, n), "event") for n in range(1, 50_001)
        )
        first = owner.run(CycleFactBatchWrite("run", CycleCommitMarker(1, at(1)), items))
        assert first.count_due_types == ()
        second = record(owner, 2, stream)
        assert second.count_due_types == ("alarm",)
        assert owner.run(CountRetentionStep()).deleted == 1
        assert owner.run(lambda db: read_retention_due(db)).count_types == ()
    finally:
        owner.close()


def test_schema_backfills_existing_fact_counters_once(tmp_path):
    path = tmp_path / "legacy.db"
    fact = build_house_fact(
        fact_type="alarm",
        where=STREAMS[2].where,
        value="old",
        when=at(1),
        source=FactSource("sensor", "sensor.a", correlation_id="legacy"),
        confidence=1,
    ).fact
    encoded = prepare_pending_fact(fact, AppendOrder(1, 1), "event").encoded
    with connect(path) as db:
        db.execute(
            "CREATE TABLE cycle_facts_v1 (run_id TEXT, cycle_id INTEGER, ordinal INTEGER, kind TEXT, fact_bytes BLOB, PRIMARY KEY (run_id, cycle_id, ordinal))"
        )
        db.execute(
            "CREATE TABLE cycle_commit_markers_v1 (run_id TEXT, cycle_id INTEGER, completed_at TEXT, PRIMARY KEY (run_id, cycle_id))"
        )
        db.execute("INSERT INTO cycle_facts_v1 VALUES ('run', 1, 1, 'event', ?)", (encoded,))
        db.execute("INSERT INTO cycle_commit_markers_v1 VALUES ('run', 1, ?)", (at(1),))
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        owner.run(prepare_cycle_batch_schema)
        assert owner.run(counters) == ((("alarm", 1, len(encoded)),), (len(encoded), None, None))
        owner.run(prepare_cycle_batch_schema)
        assert owner.run(counters) == ((("alarm", 1, len(encoded)),), (len(encoded), None, None))
    finally:
        owner.close()


def test_deadline_rounds_fractional_microseconds_up(tmp_path):
    owner = writer(tmp_path / "history.db")
    try:
        record(owner, 1, STREAMS[2])
        half = RetentionTypeWindow("alarm", (Window(14 * 86400 + 0.0000005),))
        whole = RetentionTypeWindow("alarm", (Window(14 * 86400 + 0.000001),))
        expected = format_instant(START + timedelta(days=14, seconds=1, microseconds=1))
        assert owner.run(lambda db: earliest_evictable_instants(db, (half,))) == (
            ("alarm", expected),
        )
        assert owner.run(lambda db: earliest_evictable_instants(db, (whole,))) == (
            ("alarm", expected),
        )
    finally:
        owner.close()


@pytest.mark.spec("CA4-234/S9")
@pytest.mark.spec("CA4-234/S10")
def test_failed_step_rolls_back_rows_counters_and_markers(tmp_path, monkeypatch):
    path = tmp_path / "history.db"
    owner = writer(path)
    try:
        record(owner, 1, STREAMS[0])
        record(owner, 2, STREAMS[0])
        before = owner.run(counters)
        import custom_components.heima.v3.storage.retention_steps as steps

        original = steps._delete_and_mark

        def fail(*args):
            original(*args)
            raise RuntimeError("marker failed")

        monkeypatch.setattr(steps, "_delete_and_mark", fail)
        with pytest.raises(RuntimeError, match="marker failed"):
            owner.run(CountRetentionStep(1))
        owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        assert owner.run(counters) == before
        assert (
            owner.run(lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()[0])
            == 2
        )
        assert (
            owner.run(
                lambda db: db.execute("SELECT count(*) FROM stream_early_pruning_v1").fetchone()[0]
            )
            == 0
        )
    finally:
        owner.close()


def test_missing_counter_fails_step_without_deleting_fact(tmp_path):
    path = tmp_path / "history.db"
    owner = writer(path)
    try:
        record(owner, 1, STREAMS[2])
        owner.run(
            lambda db: db.execute(
                "DELETE FROM fact_type_retention_counters_v1 WHERE fact_type = 'alarm'"
            )
        )
        with pytest.raises(ValueError, match="counter is missing"):
            owner.run(
                TimeRetentionStep(
                    format_instant(START + timedelta(days=15)), (RetentionTypeWindow("alarm", ()),)
                )
            )
        owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        assert owner.run(
            lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()
        ) == (1,)
    finally:
        owner.close()
