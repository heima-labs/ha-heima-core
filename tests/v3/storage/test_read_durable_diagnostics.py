"""Durable diagnostics read bounded owner metadata without coverage selection."""

from custom_components.heima.v3.storage.read_durable_diagnostics import read_durable_diagnostics
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_notification_outbox import (
    prepare_notification_outbox_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import prepare_queue_loss_schema
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter


def test_durable_diagnostics_empty_and_populated(tmp_path):
    writer = SQLiteTransactionWriter(tmp_path / "diagnostics.db", busy_timeout_ms=0)

    def at(second):
        return f"2026-12-03T11:00:{second:02d}.000000+00:00"

    def stage(connection):
        prepare_notification_outbox_schema(connection)
        prepare_continuity_watermark_schema(connection)
        prepare_process_interruption_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_global_queue_closure_schema(connection)
        prepare_source_age_gap_schema(connection)

    writer.run(stage)
    empty = writer.run(read_durable_diagnostics)
    assert empty.outbox == ()
    assert empty.watermark is None
    assert empty.process_interruption is None
    assert empty.stream_losses == empty.global_epochs == empty.open_source_age_gaps == ()

    def seed(connection):
        for kind in ("system.health", "person.notice"):
            for phase in ("prepared", "ready", "delivered", "retired"):
                connection.execute(
                    "INSERT INTO notification_outbox_v1 "
                    "(notification_kind, operation_id, phase, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (kind, phase, phase, at(0), at(8)),
                )
            connection.execute(
                "INSERT INTO notification_outbox_v1 "
                "(notification_kind, operation_id, phase, created_at, updated_at) "
                "VALUES (?, ?, 'ready', ?, ?)",
                (kind, "older", at(0), at(2)),
            )
        connection.execute("INSERT INTO continuity_watermark_v1 VALUES (1, ?)", (at(9),))
        connection.execute(
            "INSERT INTO process_interruptions_v1 "
            "(interruption_id, start_at, closed_at, closed_cycle_id) VALUES (1, ?, ?, 7)",
            (at(1), at(4)),
        )
        connection.execute(
            "INSERT INTO process_interruptions_v1 (interruption_id, open_slot) VALUES (2, 1)"
        )
        connection.execute(
            "INSERT INTO loss_stream_bindings_v1 VALUES ('stream', 'state', 'room.signal', '[1]')"
        )
        connection.execute(
            "INSERT INTO stream_queue_losses_v1 VALUES ('stream', ?, ?)", (at(2), at(3))
        )
        for number, open_slot in ((1, None), (2, 1)):
            connection.execute(
                "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, 1, ?)",
                (f"epoch-{number}", at(number), at(number + 1), at(number + 2), number, open_slot),
            )
        connection.execute(
            "INSERT INTO global_queue_loss_closures_v1 VALUES "
            "('epoch-1', 1, ?, 0, 0, 'g', 0, 'f', 'run', 0)",
            (at(5),),
        )
        for gap_id in ("closed", "open"):
            connection.execute(
                "INSERT INTO source_age_gap_boundaries_v1 VALUES ('stream', ?, 'opening', ?)",
                (gap_id, at(3)),
            )
        connection.execute(
            "INSERT INTO source_age_gap_boundaries_v1 VALUES ('stream', 'closed', 'closing', ?)",
            (at(4),),
        )

    writer.run(seed)
    result = writer.run(read_durable_diagnostics)
    assert len(result.outbox) == 8
    assert [
        (row.kind, row.count, row.oldest_ready_at) for row in result.outbox if row.phase == "ready"
    ] == [("person.notice", 2, at(2)), ("system.health", 2, at(2))]
    assert result.watermark == at(9)
    assert result.process_interruption is not None
    assert (
        result.process_interruption.interruption_id,
        result.process_interruption.start_at,
        result.process_interruption.open,
    ) == (2, None, True)
    assert [
        (row.kind, row.fact_type, row.where_key, row.first_lost_at, row.last_lost_at)
        for row in result.stream_losses
    ] == [("state", "room.signal", "[1]", at(2), at(3))]
    assert [(row.epoch_id, row.open, row.intake_at) for row in result.global_epochs] == [
        ("epoch-1", False, at(5)),
        ("epoch-2", True, None),
    ]
    assert [
        (row.first_lost_at, row.last_lost_at, row.invalidated_at) for row in result.global_epochs
    ] == [(at(1), at(2), at(3)), (at(2), at(3), at(4))]
    assert [(row.gap_id, row.when_utc) for row in result.open_source_age_gaps] == [("open", at(3))]

    def close_and_remove(connection):
        connection.execute("DELETE FROM process_interruptions_v1 WHERE interruption_id = 2")
        connection.execute("DELETE FROM continuity_watermark_v1")

    writer.run(close_and_remove)
    final = writer.run(read_durable_diagnostics)
    assert final.watermark is None
    assert final.process_interruption is not None
    assert final.process_interruption.interruption_id == 1
    assert final.process_interruption.start_at == at(1)
    assert final.process_interruption.closed_at == at(4)
    assert final.process_interruption.closed_cycle_id == 7
    assert final.process_interruption.open is False
    writer.close()
