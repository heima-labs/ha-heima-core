"""One-stream indexed retention steps, composed by the serialized writer."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from .global_retention_watermark import fact_store_bytes
from .indexed_retention import (
    EvictableRow,
    delete_evictable,
    first_expired_stream,
    oldest_in_stream,
    oldest_two_evictable,
)
from .retention_time_floors import effective_retention_floor
from .sqlite_cycle_batch import DEFAULT_COUNT_CEILING, DEFAULT_WATERMARK_BYTES, count_due_types
from .sqlite_retention_markers import EarlyPruningMarker, EarlyPruningWrite
from .sqlite_retention_time_floors import AdvanceTimePruningFloor, RetentionTypeWindow


@dataclass(frozen=True, slots=True)
class RetentionStepResult:
    stream_ref: str | None
    deleted: int
    latest_evicted_when: EvidenceInstant | None
    limit_exceeded: bool


@dataclass(frozen=True, slots=True)
class MeasureRetentionFootprint:
    """Store one dbstat sample without evicting a record."""

    def __call__(self, connection: Connection) -> bool:
        _transaction(connection)
        record_bytes = connection.execute(
            "SELECT record_bytes FROM fact_store_retention_v1 WHERE id = 1"
        ).fetchone()[0]
        if record_bytes == 0:
            return False
        connection.execute(
            """UPDATE fact_store_retention_v1
               SET measured_footprint = ?, measured_record_bytes = ? WHERE id = 1""",
            (fact_store_bytes(connection), record_bytes),
        ).close()
        return True


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Retention step requires an explicit transaction")


def _delete_and_mark(connection: Connection, row: EvictableRow) -> None:
    delete_evictable(connection, row)
    EarlyPruningWrite((EarlyPruningMarker(row.stream_ref, row.when),))(connection)


@dataclass(frozen=True, slots=True)
class TimeRetentionStep:
    now: EvidenceInstant
    types: tuple[RetentionTypeWindow, ...]
    after_stream_ref: str | None = None

    def __call__(self, connection: Connection) -> RetentionStepResult:
        _transaction(connection)
        parse_instant(self.now)
        cutoffs = {}
        for item in self.types:
            RetentionTypeWindow.__post_init__(item)
            cutoffs[item.fact_type] = effective_retention_floor(self.now, item.requirements, None)
        first = first_expired_stream(connection, cutoffs, self.after_stream_ref)
        if first is None:
            return RetentionStepResult(None, 0, None, False)
        selected_cutoff = cutoffs[first.fact_type]
        deleted = 0
        latest = first.when
        candidate: EvictableRow | None = first
        while candidate is not None:
            delete_evictable(connection, candidate)
            deleted += 1
            latest = candidate.when
            candidate = oldest_in_stream(connection, first.stream_ref, selected_cutoff)
        AdvanceTimePruningFloor(first.fact_type, selected_cutoff)(connection)
        return RetentionStepResult(first.stream_ref, deleted, latest, False)


@dataclass(frozen=True, slots=True)
class CountRetentionStep:
    limit: int = DEFAULT_COUNT_CEILING

    def __call__(self, connection: Connection) -> RetentionStepResult:
        _transaction(connection)
        if not 1 <= self.limit <= DEFAULT_COUNT_CEILING:
            raise ValueError("Count ceiling must be between 1 and 50,000")
        selected = None
        competing = None
        for fact_type in count_due_types(connection, self.limit):
            candidate, other = oldest_two_evictable(connection, fact_type)
            if candidate is not None and (
                selected is None or candidate.chronology < selected.chronology
            ):
                selected = candidate
                competing = other
        if selected is None:
            return RetentionStepResult(None, 0, None, bool(count_due_types(connection, self.limit)))
        deleted = 0
        latest = selected.when
        row: EvictableRow | None = selected
        while row is not None:
            count = connection.execute(
                "SELECT record_count FROM fact_type_retention_counters_v1 WHERE fact_type = ?",
                (selected.fact_type,),
            ).fetchone()
            if count is None or count[0] <= self.limit:
                break
            _delete_and_mark(connection, row)
            deleted += 1
            latest = row.when
            row = oldest_in_stream(connection, selected.stream_ref)
            if competing is not None and row is not None and row.chronology >= competing.chronology:
                break
        return RetentionStepResult(
            selected.stream_ref,
            deleted,
            latest,
            bool(count_due_types(connection, self.limit)),
        )


@dataclass(frozen=True, slots=True)
class WatermarkRetentionStep:
    watermark_bytes: int = DEFAULT_WATERMARK_BYTES
    measure: bool = False

    def __call__(self, connection: Connection) -> RetentionStepResult:
        _transaction(connection)
        if not 1 <= self.watermark_bytes <= DEFAULT_WATERMARK_BYTES:
            raise ValueError("Global retention watermark must be within 512 MiB")
        if self.measure:
            raise ValueError("Watermark measurement requires its own maintenance turn")
        record_bytes, footprint, measured_bytes = connection.execute(
            """SELECT record_bytes, measured_footprint, measured_record_bytes
               FROM fact_store_retention_v1 WHERE id = 1"""
        ).fetchone()
        if record_bytes == 0:
            return RetentionStepResult(None, 0, None, False)
        if footprint is None or measured_bytes is None:
            raise RuntimeError("Watermark measurement is missing")

        def exceeded() -> bool:
            current = connection.execute(
                "SELECT record_bytes FROM fact_store_retention_v1 WHERE id = 1"
            ).fetchone()[0]
            return footprint * current > self.watermark_bytes * measured_bytes

        if not exceeded():
            return RetentionStepResult(None, 0, None, False)
        selected, competing = oldest_two_evictable(connection)
        if selected is None:
            return RetentionStepResult(None, 0, None, True)
        deleted = 0
        latest = selected.when
        row: EvictableRow | None = selected
        while row is not None and exceeded():
            _delete_and_mark(connection, row)
            deleted += 1
            latest = row.when
            row = oldest_in_stream(connection, selected.stream_ref)
            if competing is not None and row is not None and row.chronology >= competing.chronology:
                break
        return RetentionStepResult(selected.stream_ref, deleted, latest, exceeded())
