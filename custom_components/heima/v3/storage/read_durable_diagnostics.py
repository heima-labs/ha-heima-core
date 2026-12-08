"""Read bounded durable diagnostics metadata in one SQLite worker request."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant


@dataclass(frozen=True, slots=True)
class OutboxCount:
    kind: str
    phase: str
    count: int
    oldest_ready_at: EvidenceInstant | None


@dataclass(frozen=True, slots=True)
class ProcessInterruption:
    interruption_id: int
    start_at: EvidenceInstant | None
    closed_at: EvidenceInstant | None
    closed_cycle_id: int | None
    open: bool


@dataclass(frozen=True, slots=True)
class BoundStreamLoss:
    kind: str
    fact_type: str
    where_key: str
    first_lost_at: EvidenceInstant
    last_lost_at: EvidenceInstant


@dataclass(frozen=True, slots=True)
class GlobalLossEpoch:
    epoch_id: str
    first_lost_at: EvidenceInstant
    last_lost_at: EvidenceInstant
    invalidated_at: EvidenceInstant
    open: bool
    intake_at: EvidenceInstant | None


@dataclass(frozen=True, slots=True)
class OpenSourceAgeGap:
    kind: str
    fact_type: str
    where_key: str
    gap_id: str
    when_utc: EvidenceInstant


@dataclass(frozen=True, slots=True)
class DurableDiagnosticsRead:
    outbox: tuple[OutboxCount, ...]
    watermark: EvidenceInstant | None
    process_interruption: ProcessInterruption | None
    stream_losses: tuple[BoundStreamLoss, ...]
    global_epochs: tuple[GlobalLossEpoch, ...]
    open_source_age_gaps: tuple[OpenSourceAgeGap, ...]


def _rows(connection: Connection, sql: str) -> list[tuple]:
    cursor = connection.execute(sql)
    try:
        return cursor.fetchall()
    finally:
        cursor.close()


def _first_row(connection: Connection, sql: str) -> tuple | None:
    cursor = connection.execute(sql)
    try:
        return cursor.fetchone()
    finally:
        cursor.close()


def read_durable_diagnostics(connection: Connection) -> DurableDiagnosticsRead:
    """Return durable diagnostics values without claiming historical coverage."""
    outbox = tuple(
        OutboxCount(kind, phase, count, oldest)
        for kind, phase, count, oldest in _rows(
            connection,
            """SELECT notification_kind, phase, COUNT(*),
                      CASE WHEN phase = 'ready' THEN MIN(updated_at) ELSE NULL END
               FROM notification_outbox_v1 GROUP BY notification_kind, phase
               ORDER BY notification_kind, phase""",
        )
    )
    watermark_row = _first_row(
        connection, "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
    )
    interruption_row = _first_row(
        connection,
        """SELECT interruption_id, start_at, closed_at, closed_cycle_id, open_slot
           FROM process_interruptions_v1 ORDER BY interruption_id DESC LIMIT 1""",
    )
    interruption = (
        ProcessInterruption(
            interruption_row[0],
            interruption_row[1],
            interruption_row[2],
            interruption_row[3],
            interruption_row[4] == 1,
        )
        if interruption_row is not None
        else None
    )
    losses = tuple(
        BoundStreamLoss(*row)
        for row in _rows(
            connection,
            """SELECT b.kind, b.fact_type, b.where_key, l.first_lost_at, l.last_lost_at
               FROM stream_queue_losses_v1 AS l JOIN loss_stream_bindings_v1 AS b
                 ON b.stream_ref = l.stream_ref
               ORDER BY b.kind, b.fact_type, b.where_key, l.first_lost_at, l.last_lost_at""",
        )
    )
    epochs = tuple(
        GlobalLossEpoch(row[0], row[1], row[2], row[3], row[4] == 1, row[5])
        for row in _rows(
            connection,
            """SELECT e.epoch_id, e.first_lost_at, e.last_lost_at, e.invalidated_at,
                      e.open_slot, c.intake_at
               FROM global_queue_loss_epochs_v1 AS e
               LEFT JOIN global_queue_loss_closures_v1 AS c ON c.epoch_id = e.epoch_id
               ORDER BY e.invalidation_cycle_id, e.invalidation_ordinal, e.epoch_id""",
        )
    )
    source_gaps = tuple(
        OpenSourceAgeGap(*row)
        for row in _rows(
            connection,
            """SELECT b.kind, b.fact_type, b.where_key, o.gap_id, o.when_utc
               FROM source_age_gap_boundaries_v1 AS o
               JOIN loss_stream_bindings_v1 AS b ON b.stream_ref = o.stream_ref
               WHERE o.boundary = 'opening' AND NOT EXISTS (
                   SELECT 1 FROM source_age_gap_boundaries_v1 AS c
                   WHERE c.stream_ref = o.stream_ref AND c.gap_id = o.gap_id
                     AND c.boundary = 'closing')
               ORDER BY b.kind, b.fact_type, b.where_key, o.gap_id""",
        )
    )
    return DurableDiagnosticsRead(
        outbox,
        watermark_row[0] if watermark_row is not None else None,
        interruption,
        losses,
        epochs,
        source_gaps,
    )
