"""Read the latest durable cycle or observation instant for clock bootstrap."""

from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant

_BOUNDARIES = (
    "SELECT MAX(completed_at) FROM cycle_commit_markers_v1",
    "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1",
    "SELECT MAX(start_at) FROM process_interruptions_v1",
    "SELECT MAX(closed_at) FROM process_interruptions_v1",
    "SELECT stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1",
    "SELECT MAX(when_utc) FROM clock_gap_boundaries_v1",
    "SELECT MAX(when_utc) FROM source_age_gap_boundaries_v1",
    "SELECT MAX(last_lost_at) FROM stream_queue_losses_v1",
    "SELECT MAX(last_lost_at) FROM global_queue_loss_epochs_v1",
    "SELECT MAX(invalidated_at) FROM global_queue_loss_epochs_v1",
    "SELECT MAX(intake_at) FROM global_queue_loss_closures_v1",
)


def read_durable_clock_floor(connection: Connection) -> EvidenceInstant | None:
    """Read one startup snapshot on the worker after all schemas are staged.

    SQL strings are fixed internal queries. Every candidate must be a canonical
    instant; a corrupt latest boundary aborts bootstrap instead of lowering
    the history floor. The new process opening has already consumed any stop.
    """
    if not connection.in_transaction:
        raise RuntimeError("Durable clock floor requires an explicit transaction")
    latest = None
    for statement in _BOUNDARIES:
        row = connection.execute(statement).fetchone()
        if row is None or row[0] is None:
            continue
        parse_instant(row[0])
        if latest is None or row[0] > latest:
            latest = row[0]
    return latest


def read_durable_cycle_id_floor(connection: Connection) -> int:
    """Preserve append-order monotonicity across process-local run IDs."""
    if not connection.in_transaction:
        raise RuntimeError("Durable cycle floor requires an explicit transaction")
    row = connection.execute(
        """SELECT MAX(cycle_id) FROM cycle_commit_markers_v1"""
    ).fetchone()
    marker_floor = 0 if row is None or row[0] is None else row[0]
    row = connection.execute(
        """SELECT MAX(invalidation_cycle_id) FROM global_queue_loss_epochs_v1"""
    ).fetchone()
    loss_floor = 0 if row is None or row[0] is None else row[0]
    return max(marker_floor, loss_floor)
