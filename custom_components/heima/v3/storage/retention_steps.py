"""One-stream indexed retention steps, composed by the serialized writer."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from .global_retention_watermark import fact_store_bytes
from .indexed_retention import EvictableRow, delete_evictable, oldest_evictable, oldest_in_stream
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

    def __call__(self, connection: Connection) -> RetentionStepResult:
        _transaction(connection)
        parse_instant(self.now)
        selected: tuple[EvictableRow, EvidenceInstant] | None = None
        for item in self.types:
            RetentionTypeWindow.__post_init__(item)
            cutoff = effective_retention_floor(self.now, item.requirements, None)
            row = oldest_evictable(connection, item.fact_type, cutoff)
            if row is not None and (selected is None or row.chronology < selected[0].chronology):
                selected = (row, cutoff)
        if selected is None:
            return RetentionStepResult(None, 0, None, False)
        first, selected_cutoff = selected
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
        for fact_type in count_due_types(connection, self.limit):
            candidate = oldest_evictable(connection, fact_type)
            if candidate is not None and (
                selected is None or candidate.chronology < selected.chronology
            ):
                selected = candidate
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
            next_oldest = oldest_evictable(connection, selected.fact_type)
            row = (
                next_oldest
                if next_oldest is not None and next_oldest.stream_ref == selected.stream_ref
                else None
            )
        return RetentionStepResult(
            selected.stream_ref,
            deleted,
            latest,
            bool(count_due_types(connection, self.limit)),
        )


@dataclass(frozen=True, slots=True)
class WatermarkRetentionStep:
    watermark_bytes: int = DEFAULT_WATERMARK_BYTES
    measure: bool = True

    def __call__(self, connection: Connection) -> RetentionStepResult:
        _transaction(connection)
        if not 1 <= self.watermark_bytes <= DEFAULT_WATERMARK_BYTES:
            raise ValueError("Global retention watermark must be within 512 MiB")
        record_bytes, footprint, measured_bytes = connection.execute(
            """SELECT record_bytes, measured_footprint, measured_record_bytes
               FROM fact_store_retention_v1 WHERE id = 1"""
        ).fetchone()
        if record_bytes == 0:
            return RetentionStepResult(None, 0, None, False)
        if self.measure or footprint is None:
            footprint = fact_store_bytes(connection)
            measured_bytes = record_bytes
            connection.execute(
                """UPDATE fact_store_retention_v1
                   SET measured_footprint = ?, measured_record_bytes = ? WHERE id = 1""",
                (footprint, measured_bytes),
            ).close()
        assert measured_bytes is not None and footprint is not None

        def exceeded() -> bool:
            current = connection.execute(
                "SELECT record_bytes FROM fact_store_retention_v1 WHERE id = 1"
            ).fetchone()[0]
            return footprint * current > self.watermark_bytes * measured_bytes

        if not exceeded():
            return RetentionStepResult(None, 0, None, False)
        selected = oldest_evictable(connection)
        if selected is None:
            return RetentionStepResult(None, 0, None, True)
        deleted = 0
        latest = selected.when
        row: EvictableRow | None = selected
        while row is not None and exceeded():
            _delete_and_mark(connection, row)
            deleted += 1
            latest = row.when
            next_oldest = oldest_evictable(connection)
            row = (
                next_oldest
                if next_oldest is not None and next_oldest.stream_ref == selected.stream_ref
                else None
            )
        return RetentionStepResult(selected.stream_ref, deleted, latest, exceeded())
