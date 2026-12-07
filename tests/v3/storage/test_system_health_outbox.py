"""system.health audit facts and their atomic outbox records."""

from datetime import UTC, datetime, timedelta
from sqlite3 import connect

import pytest

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.operational_event import OperationalEventValue
from custom_components.heima.v3.contracts.payloads import validate_house_fact_value
from custom_components.heima.v3.contracts.runtime_health import RuntimeHealthOccurrence
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import (
    PendingNotification,
    prepare_pending_fact,
)
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.runtime.system_health_notification import (
    SYSTEM_HEALTH_TAG,
    system_health_fact,
)
from custom_components.heima.v3.storage.global_retention_watermark import (
    fact_store_bytes,
)
from custom_components.heima.v3.storage.retention_due import earliest_evictable_instants
from custom_components.heima.v3.storage.retention_steps import (
    CountRetentionStep,
    MeasureRetentionFootprint,
    TimeRetentionStep,
    WatermarkRetentionStep,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    _append_once_key,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_notification_outbox import (
    TransitionOutboxRecord,
    read_ready_outbox,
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


def at(seconds: int = 0):
    return format_instant(datetime(2026, 12, 1, tzinfo=UTC) + timedelta(seconds=seconds))


def occurrence(phase="error_opened", causes=("no_active_manifest",)):
    return RuntimeHealthOccurrence("a" * 64, 1, phase, causes, at())


def prepared(event=None, *, cycle=1, ordinal=1, delivery=None):
    event = occurrence() if event is None else event
    if delivery is None:
        delivery = PendingNotification(
            event.operation_id, "retired" if event.phase == "causes_changed" else None
        )
    return prepare_pending_fact(
        system_health_fact(event),
        AppendOrder(cycle, ordinal),
        "event",
        notification=delivery,
    )


def batch(items, *, cycle=1, completed=1):
    return CycleFactBatchWrite("run-1", CycleCommitMarker(cycle, at(completed)), items)


def rows(path):
    with connect(path) as db:
        return (
            tuple(db.execute("SELECT run_id, cycle_id, ordinal FROM cycle_facts_v1")),
            tuple(
                db.execute(
                    "SELECT notification_kind, operation_id, phase, notification_key, created_at, updated_at FROM notification_outbox_v1"
                )
            ),
        )


@pytest.mark.parametrize("terminal", [None, "delivered", "retired"])
def test_outbox_batch_uses_notification_sidecar_for_any_kind(tmp_path, terminal):
    operation_id = "a" * 64
    fact = build_house_fact(
        fact_type="test.alert",
        value=OperationalEventValue(
            "test.alert:" + operation_id, "error", 1, {"phase": "arbitrary"}
        ),
        where=Location("casa"),
        when=at(),
        source=FactSource("system", "test.alert", correlation_id=operation_id),
        confidence=1,
    ).fact
    item = prepare_pending_fact(
        fact,
        AppendOrder(1, 1),
        "event",
        notification=PendingNotification(operation_id, terminal),
    )
    path = tmp_path / "test-kind.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch((item,)))
        assert rows(path)[1][0][:3] == ("test.alert", operation_id, terminal or "ready")
        assert len(rows(path)[0]) == 1
    finally:
        db.close()


def test_non_notification_event_before_pair_does_not_skip_outbox_insert(tmp_path):
    operation_id = "a" * 64
    ordinary = build_house_fact(
        fact_type="test.ordinary_event",
        value={"event_id": "ordinary"},
        where=Location("casa"),
        when=at(),
        source=FactSource("system", "test.ordinary_event", correlation_id="ordinary"),
        confidence=1,
    ).fact
    notification = build_house_fact(
        fact_type="test.alert",
        value=OperationalEventValue("test.alert:" + operation_id, "error", 1, {}),
        where=Location("casa"),
        when=at(),
        source=FactSource("system", "test.alert", correlation_id=operation_id),
        confidence=1,
    ).fact
    items = (
        prepare_pending_fact(ordinary, AppendOrder(1, 1), "event"),
        prepare_pending_fact(
            notification,
            AppendOrder(1, 2),
            "event",
            notification=PendingNotification(operation_id),
        ),
    )
    path = tmp_path / "mixed.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch(items))
        assert len(rows(path)[0]) == 2
        assert rows(path)[1][0][:3] == ("test.alert", operation_id, "ready")
    finally:
        db.close()


@pytest.mark.spec("CA4-226/S1")
@pytest.mark.spec("CA4-226/S7")
def test_health_context_has_only_closed_scalar_entries():
    fact = system_health_fact(occurrence())
    assert type(fact.value) is OperationalEventValue
    assert fact.value.context == {
        "operation_id": "a" * 64,
        "transition_sequence": 1,
        "phase": "error_opened",
        "causes": '["no_active_manifest"]',
    }
    validate_house_fact_value(
        OperationalEventValue(
            fact.value.notification_key,
            fact.value.severity,
            fact.value.context_version,
            dict(fact.value.context),
        )
    )
    assert fact.when == at()


@pytest.mark.spec("CA4-226/S2")
def test_two_causes_keep_contract_order_in_json_text():
    event = occurrence(causes=("no_active_manifest", "persistence_write_failing"))
    assert system_health_fact(event).value.context["causes"] == (
        '["no_active_manifest","persistence_write_failing"]'
    )


@pytest.mark.spec("CA4-225/S1")
def test_error_and_restored_share_fixed_tag():
    assert SYSTEM_HEALTH_TAG == "heima:system.health:4f53cda18c2baa0c0354bb5f9a3ecbe5"
    assert system_health_fact(occurrence("restored")).value.notification_key == (
        system_health_fact(occurrence()).value.notification_key
    )


@pytest.mark.spec("CA4-224/S2")
def test_ready_and_fact_commit_once_and_conflict_is_rejected(tmp_path):
    path = tmp_path / "health.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch((prepared(), prepared(ordinal=2))))
        assert len(rows(path)[0]) == len(rows(path)[1]) == 1
        assert rows(path)[1][0][2:] == ("ready", "system.health:" + "a" * 64, at(1), at(1))
        db.run(batch((prepared(cycle=2),), cycle=2, completed=2))
        assert len(rows(path)[0]) == len(rows(path)[1]) == 1
        with pytest.raises(ValueError, match="conflicting content"):
            db.run(batch((prepared(occurrence("restored"), cycle=3),), cycle=3, completed=3))
    finally:
        db.close()


def test_scoped_outbox_read_uses_committing_cycle_and_commit_marker(tmp_path):
    path = tmp_path / "scoped.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        ordinary = build_house_fact(
            fact_type="test.ordinary_event",
            value={"event_id": "ordinary"},
            where=Location("casa"),
            when=at(),
            source=FactSource("system", "test.ordinary_event", correlation_id="ordinary"),
            confidence=1,
        ).fact
        db.run(
            batch(
                (
                    prepare_pending_fact(ordinary, AppendOrder(1, 1), "event"),
                    prepared(ordinal=2),
                )
            )
        )
        other = RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), at(2))
        db.run(batch((prepared(other, cycle=2),), cycle=2, completed=2))
        third = RuntimeHealthOccurrence("c" * 64, 3, "error_opened", ("no_active_manifest",), at(3))
        db.run(batch((prepared(third, cycle=3),), cycle=3, completed=3))
        db.run(
            lambda connection: TransitionOutboxRecord(
                "system.health", "b" * 64, "delivered", at(3)
            )(connection)
        )
        with connect(path) as connection:
            connection.execute("BEGIN")
            records = read_ready_outbox(connection, "system.health", ("a" * 64,), False)
            assert len(records) == 1
            assert records[0].fact == system_health_fact(occurrence())
            assert records[0].order == (at(), 1, 2)
            assert read_ready_outbox(connection, "system.health", ("b" * 64,), False) == ()
            assert [
                row.operation_id
                for row in read_ready_outbox(
                    connection, "system.health", ("a" * 64, "c" * 64), False
                )
            ] == ["a" * 64, "c" * 64]
            assert [row.operation_id for row in read_ready_outbox(connection)] == [
                "a" * 64,
                "b" * 64,
                "c" * 64,
            ]
            connection.rollback()
            connection.execute(
                "DELETE FROM cycle_commit_markers_v1 WHERE run_id = ? AND cycle_id = ?",
                ("run-1", 1),
            )
            connection.commit()
            connection.execute("BEGIN")
            assert read_ready_outbox(connection, "system.health", ("a" * 64,), False) == ()
    finally:
        db.close()


@pytest.mark.parametrize(
    "operation_id,notification_key",
    [("", "system.health:"), (17, "system.health:17"), ("a" * 64, "wrong:key")],
)
def test_append_once_rejects_missing_or_mismatched_layer6_key(operation_id, notification_key):
    base = system_health_fact(occurrence())
    value = OperationalEventValue(
        notification_key,
        "error",
        1,
        {**base.value.context, "operation_id": operation_id},
    )
    fact = build_house_fact(
        fact_type="system.health",
        value=value,
        where=base.where,
        when=base.when,
        source=base.how.source,
        confidence=1,
    ).fact
    with pytest.raises(ValueError, match="stable operation id"):
        _append_once_key(
            prepare_pending_fact(
                fact, AppendOrder(1, 1), "event", notification=PendingNotification("a" * 64)
            )
        )


@pytest.mark.spec("CA4-224/S3")
@pytest.mark.spec("CA4-224/S5")
def test_memory_delivery_is_recorded_with_first_successful_batch(tmp_path):
    path = tmp_path / "health.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        delivery = PendingNotification("a" * 64)
        item = prepared(delivery=delivery)
        delivery.mark_memory_delivered()
        db.run(batch((item,)))
        assert rows(path)[1][0][2] == "delivered"
    finally:
        db.close()


@pytest.mark.spec("CA4-224/S5")
def test_failed_batch_then_memory_delivery_commits_delivered_once(tmp_path):
    path = tmp_path / "failed.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    db.run(prepare_cycle_batch_schema)
    delivery = PendingNotification("a" * 64)
    item = prepared(delivery=delivery)

    def fail_after_pair(connection):
        batch((item,))(connection)
        raise RuntimeError("batch failed")

    with pytest.raises(RuntimeError, match="batch failed"):
        db.run(fail_after_pair)
    assert rows(path) == ((), ())
    delivery.mark_memory_delivered()
    retry = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        retry.run(batch((item,)))
        assert len(rows(path)[0]) == 1
        assert rows(path)[1][0][2] == "delivered"
    finally:
        retry.close()


def test_audit_only_phase_retires_in_committing_batch(tmp_path):
    path = tmp_path / "health.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch((prepared(occurrence("causes_changed")),)))
        assert len(rows(path)[0]) == 1
        assert rows(path)[1][0][2] == "retired"
    finally:
        db.close()


@pytest.mark.spec("CA4-224/S11")
def test_cycle_without_notification_has_no_outbox_record(tmp_path):
    path = tmp_path / "empty.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch(()))
        assert rows(path) == ((), ())
    finally:
        db.close()


@pytest.mark.spec("CA4-224/S6")
def test_queue_discards_notification_as_one_item_without_outbox_row(tmp_path):
    path = tmp_path / "overflow.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        item = prepared()
        queue = FactRetryQueue(
            (LossStreamBinding("event.health", "event", "system.health", item.fact.where),),
            capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
            + len(StreamQueueLoss("event.health", at(), at()).projection().canonical_bytes),
        )
        outcome = queue.admit(item)
        assert outcome.discarded == (AppendOrder(1, 1),)
        assert queue.stream_losses == (StreamQueueLoss("event.health", at(), at()),)
        assert queue.global_loss is None
        assert rows(path) == ((), ())
    finally:
        db.close()


@pytest.mark.spec("CA4-234/S7")
def test_ready_fact_survives_time_pruning_until_delivery(tmp_path):
    path = tmp_path / "retention.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(
            lambda connection: (
                prepare_cycle_batch_schema(connection),
                prepare_queue_loss_schema(connection),
                prepare_retention_time_floor_schema(connection),
            )
        )
        db.run(
            LossBindingWrite(
                (LossStreamBinding("event.health", "event", "system.health", Location("casa")),)
            )
        )
        inserted = db.run(batch((prepared(),)))
        assert inserted.newly_evictable == ()
        windows = (RetentionTypeWindow("system.health", ()),)
        assert db.run(lambda connection: earliest_evictable_instants(connection, windows)) == ()
        prune = TimeRetentionStep(
            at(30 * 86400),
            (RetentionTypeWindow("system.health", ()),),
        )
        assert db.run(prune).deleted == 0
        assert len(rows(path)[0]) == 1
        transition = TransitionOutboxRecord("system.health", "a" * 64, "delivered", at(2))
        assert db.run(transition) is True
        assert db.run(transition) is False
        assert db.run(lambda connection: earliest_evictable_instants(connection, windows)) == (
            (
                "system.health",
                format_instant(datetime(2026, 12, 15, tzinfo=UTC) + timedelta(microseconds=1)),
            ),
        )
        assert db.run(prune).deleted == 1
        assert rows(path)[0] == ()
        assert rows(path)[1][0][2] == "delivered"
    finally:
        db.close()


def test_outbox_transition_validates_identity_and_retirement(tmp_path):
    with pytest.raises(ValueError, match="identity"):
        TransitionOutboxRecord("system.health", "", "delivered", at(2))
    with pytest.raises(ValueError, match="identity"):
        TransitionOutboxRecord("", "a" * 64, "delivered", at(2))
    path = tmp_path / "retire.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        db.run(batch((prepared(),)))
        assert db.run(TransitionOutboxRecord("system.health", "a" * 64, "retired", at(2)))
        assert rows(path)[1][0][2] == "retired"
    finally:
        db.close()


def test_count_pruning_skips_ready_health_fact(tmp_path):
    path = tmp_path / "count.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(
            lambda connection: (
                prepare_cycle_batch_schema(connection),
                prepare_queue_loss_schema(connection),
                prepare_retention_marker_schema(connection),
            )
        )
        db.run(
            LossBindingWrite(
                (LossStreamBinding("event.health", "event", "system.health", Location("casa")),)
            )
        )
        db.run(batch((prepared(),)))
        later = RuntimeHealthOccurrence("b" * 64, 2, "restored", ("no_active_manifest",), at(1))
        db.run(batch((prepared(later, cycle=2),), cycle=2, completed=2))
        db.run(TransitionOutboxRecord("system.health", "b" * 64, "delivered", at(3)))
        result = db.run(CountRetentionStep(1))
        assert result.deleted == 1
        assert rows(path)[0] == (("run-1", 1, 1),)
    finally:
        db.close()


def test_global_watermark_keeps_ready_health_fact(tmp_path):
    path = tmp_path / "global.sqlite"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(
            lambda connection: (
                prepare_cycle_batch_schema(connection),
                prepare_queue_loss_schema(connection),
                prepare_retention_marker_schema(connection),
            )
        )
        db.run(
            LossBindingWrite(
                (
                    LossStreamBinding("event.health", "event", "system.health", Location("casa")),
                    LossStreamBinding("event.extra", "event", "diagnostic.extra", Location("casa")),
                )
            )
        )
        db.run(batch((prepared(),)))
        watermark = db.run(fact_store_bytes)
        for cycle in range(2, 8):
            fact = build_house_fact(
                fact_type="diagnostic.extra",
                value="x" * 7000,
                where=Location("casa"),
                when=at(cycle),
                source=FactSource("system", "diagnostic", correlation_id=str(cycle)),
                confidence=1,
            ).fact
            item = prepare_pending_fact(fact, AppendOrder(cycle, 1), "event")
            db.run(batch((item,), cycle=cycle, completed=cycle))
        db.run(MeasureRetentionFootprint())
        result = db.run(WatermarkRetentionStep(watermark))
        assert result.deleted > 0
        assert rows(path)[0][0] == ("run-1", 1, 1)
    finally:
        db.close()
