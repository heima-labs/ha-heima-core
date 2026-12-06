"""Atomic cycle facts/marker SQL; host owns sealing, losses and receipt publication."""

from collections.abc import Mapping
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.house_facts import house_fact_canonical_bytes
from ..contracts.instants import EvidenceInstant
from ..contracts.operational_event import OperationalEventValue
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.state_acceptance import CompletedCycleBoundary
from .global_retention_watermark import DEFAULT_WATERMARK_BYTES
from .history_record_selection import _where_projection, prepare_history_query_index
from .sqlite_notification_outbox import prepare_notification_outbox_schema

DEFAULT_COUNT_CEILING = 50_000


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Cycle batch SQL requires an explicit transaction")


def _namespace(run_id: str, marker: CycleCommitMarker) -> None:
    if not run_id:
        raise ValueError("Cycle batch namespace must be nonempty")
    CycleCommitMarker.__post_init__(marker)
    freeze_persisted_projection(
        {"run_id": run_id, "cycle_id": marker.cycle_id, "completed_at": marker.completed_at}
    )


def prepare_cycle_batch_schema(connection: Connection) -> None:
    """Compose inside worker-owned storage staging; no implicit COMMIT."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS cycle_commit_markers_v1 (
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL,
            completed_at TEXT NOT NULL,
            PRIMARY KEY (run_id, cycle_id)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS cycle_facts_v1 (
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL,
            ordinal INTEGER NOT NULL CHECK(ordinal >= 1),
            kind TEXT NOT NULL CHECK(kind IN ('state', 'event')),
            fact_bytes BLOB NOT NULL,
            PRIMARY KEY (run_id, cycle_id, ordinal)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS cycle_event_operations_v1 (
            fact_type TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            fact_bytes BLOB NOT NULL,
            run_id TEXT NOT NULL,
            cycle_id INTEGER NOT NULL,
            PRIMARY KEY (fact_type, operation_id)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE INDEX IF NOT EXISTS cycle_event_operations_by_cycle_v1
           ON cycle_event_operations_v1 (run_id, cycle_id, fact_type, operation_id)"""
    ).close()
    prepare_notification_outbox_schema(connection)
    prepare_retention_counter_schema(connection)


def prepare_retention_counter_schema(connection: Connection) -> None:
    """Install counters once, backfilling an existing store with SQL aggregates."""
    _transaction(connection)
    present = connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'fact_type_retention_counters_v1'"
    ).fetchone()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS fact_type_retention_counters_v1 (
            fact_type TEXT PRIMARY KEY NOT NULL,
            record_count INTEGER NOT NULL CHECK(record_count >= 0),
            record_bytes INTEGER NOT NULL CHECK(record_bytes >= 0)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS fact_store_retention_v1 (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            record_bytes INTEGER NOT NULL CHECK(record_bytes >= 0),
            measured_footprint INTEGER CHECK(measured_footprint > 0),
            measured_record_bytes INTEGER CHECK(measured_record_bytes > 0),
            CHECK((measured_footprint IS NULL) = (measured_record_bytes IS NULL))
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE INDEX IF NOT EXISTS fact_type_retention_due_v1
           ON fact_type_retention_counters_v1 (record_count, fact_type)"""
    ).close()
    if present is None:
        if connection.execute("SELECT 1 FROM cycle_facts_v1 LIMIT 1").fetchone() is not None:
            prepare_history_query_index(connection)
            connection.execute(
                """INSERT INTO fact_type_retention_counters_v1
                   SELECT json_extract(fact_bytes, '$.fact.fact_type'), COUNT(*),
                          SUM(length(fact_bytes)) FROM cycle_facts_v1
                          INDEXED BY cycle_facts_history_lookup_v1
                   GROUP BY json_extract(fact_bytes, '$.fact.fact_type')"""
            ).close()
    connection.execute(
        """INSERT OR IGNORE INTO fact_store_retention_v1
           SELECT 1, coalesce(sum(record_bytes), 0), NULL, NULL
           FROM fact_type_retention_counters_v1"""
    ).close()


def watermark_due(connection: Connection, watermark_bytes: int = DEFAULT_WATERMARK_BYTES) -> bool:
    row = connection.execute(
        """SELECT record_bytes, measured_footprint, measured_record_bytes
           FROM fact_store_retention_v1 WHERE id = 1"""
    ).fetchone()
    if row is None:
        raise ValueError("Retention store counters are missing")
    current, footprint, measured = row
    return current > 0 and (footprint is None or footprint * current >= watermark_bytes * measured)


def count_due_types(connection: Connection, limit: int = DEFAULT_COUNT_CEILING) -> tuple[str, ...]:
    return tuple(
        row[0]
        for row in connection.execute(
            """SELECT fact_type FROM fact_type_retention_counters_v1
               WHERE record_count > ? ORDER BY fact_type""",
            (limit,),
        )
    )


def _append_once_key(item: PreparedPendingFact) -> tuple[str, str] | None:
    fact_type = item.fact.fact_type
    if item.notification is not None:
        value = item.fact.value
        if not isinstance(value, OperationalEventValue):
            raise ValueError("Layer-6 event needs an OperationalEventValue")
        notification_key = item.notification.operation_id
        if value.notification_key != fact_type + ":" + notification_key:
            raise ValueError("Layer-6 event needs its stable operation id")
        return fact_type, notification_key
    if fact_type not in ("actuator.target_lifecycle", "actuator.apply_outcome"):
        return None
    value = item.fact.value
    if not isinstance(value, Mapping):
        raise ValueError("Append-once event needs an object value")
    key = value.get("event_id" if fact_type == "actuator.target_lifecycle" else "operation_id")
    if not isinstance(key, str) or not key:
        raise ValueError("Append-once event needs a stable operation id")
    return fact_type, key


def _effective_items(
    connection: Connection,
    run_id: str,
    cycle_id: int,
    items: tuple[PreparedPendingFact, ...],
) -> tuple[tuple[PreparedPendingFact, ...], tuple[tuple[str, str, bytes], ...]]:
    included: list[PreparedPendingFact] = []
    new_operations: list[tuple[str, str, bytes]] = []
    local: dict[tuple[str, str], bytes] = {}
    for item in items:
        key = _append_once_key(item)
        if key is None:
            included.append(item)
            continue
        encoded_fact = house_fact_canonical_bytes(item.fact)
        if key in local:
            if local[key] != encoded_fact:
                raise ValueError("Append-once operation id has conflicting content")
            continue
        local[key] = encoded_fact
        row = connection.execute(
            "SELECT fact_bytes, run_id, cycle_id FROM cycle_event_operations_v1 WHERE fact_type = ? AND operation_id = ?",
            key,
        ).fetchone()
        if row is None:
            new_operations.append((*key, encoded_fact))
            included.append(item)
        elif row[0] != encoded_fact:
            raise ValueError("Append-once operation id has conflicting content")
        elif row[1:] == (run_id, cycle_id):
            included.append(item)
    return tuple(included), tuple(new_operations)


@dataclass(frozen=True, slots=True)
class CycleBatchResult:
    """Candidate until COMMIT; inserted concerns this operation, not other writes."""

    run_id: str
    marker: CycleCommitMarker
    inserted: bool
    newly_evictable: tuple[tuple[str, EvidenceInstant], ...] = ()
    count_due_types: tuple[str, ...] = ()
    watermark_due: bool = False

    def __post_init__(self) -> None:
        _namespace(self.run_id, self.marker)


@dataclass(frozen=True, slots=True)
class CycleFactBatchWrite:
    """One cycle's original prepared references; no duplicate payload encoding.

    Caller proves full end-of-cycle boundary, independently accounts audit/losses
    and composes other required metadata before dispatch. This shape is not that
    proof, a clean shutdown, a latest-value validity claim or a queue receipt.
    """

    run_id: str
    marker: CycleCommitMarker
    items: tuple[PreparedPendingFact, ...]

    def __post_init__(self) -> None:
        _namespace(self.run_id, self.marker)
        previous_ordinal = 0
        previous_when = None
        for item in self.items:
            if item.candidate.order.cycle_id != self.marker.cycle_id:
                raise ValueError("Cycle fact belongs to another cycle")
            if item.candidate.order.ordinal <= previous_ordinal:
                raise ValueError("Cycle facts must preserve strict append order")
            if previous_when is not None:
                if item.fact.when < previous_when:
                    raise ValueError("Cycle fact instant regresses within the cycle")
            previous_ordinal = item.candidate.order.ordinal
            previous_when = item.fact.when

    def __call__(self, connection: Connection) -> CycleBatchResult:
        self.__post_init__()
        _transaction(connection)
        cursor = connection.execute(
            """SELECT completed_at FROM cycle_commit_markers_v1
               WHERE run_id = ? AND cycle_id = ?""",
            (self.run_id, self.marker.cycle_id),
        )
        try:
            stored_marker = cursor.fetchone()
        finally:
            cursor.close()
        cursor = connection.execute(
            """SELECT ordinal, kind, fact_bytes FROM cycle_facts_v1
               WHERE run_id = ? AND cycle_id = ? ORDER BY ordinal""",
            (self.run_id, self.marker.cycle_id),
        )
        try:
            stored_facts = tuple(cursor)
        finally:
            cursor.close()
        effective, new_operations = _effective_items(
            connection, self.run_id, self.marker.cycle_id, self.items
        )
        expected = tuple(
            (item.candidate.order.ordinal, item.candidate.kind, item.encoded) for item in effective
        )
        if stored_marker is not None:
            if stored_marker != (self.marker.completed_at,):
                raise ValueError("Committed cycle already has a different completion instant")
            if stored_facts != expected:
                raise ValueError("Committed cycle already has a different fact batch")
            return CycleBatchResult(self.run_id, self.marker, False)
        if stored_facts:
            raise ValueError("Unmarked cycle already contains facts")
        newly_evictable: dict[str, EvidenceInstant] = {}
        state_items: dict[tuple[str, str], list[PreparedPendingFact]] = {}
        added: dict[str, tuple[int, int]] = {}
        for item in effective:
            fact_type = item.fact.fact_type
            count, size = added.get(fact_type, (0, 0))
            added[fact_type] = (count + 1, size + len(item.encoded))
            if item.candidate.kind == "state":
                state_items.setdefault((fact_type, _where_projection(item.fact.where)), []).append(
                    item
                )
            elif item.notification is None or item.notification.terminal_phase is not None:
                previous = newly_evictable.get(fact_type)
                if previous is None or item.fact.when < previous:
                    newly_evictable[fact_type] = item.fact.when
        for (fact_type, where), stream_items in state_items.items():
            predecessor = connection.execute(
                """SELECT json_extract(fact_bytes, '$.fact.when') FROM cycle_facts_v1
                   WHERE kind = 'state' AND json_extract(fact_bytes, '$.fact.fact_type') = ?
                     AND json_extract(fact_bytes, '$.fact.where') = ?
                   ORDER BY json_extract(fact_bytes, '$.fact.when') DESC,
                            cycle_id DESC, ordinal DESC, run_id DESC LIMIT 1""",
                (fact_type, where),
            ).fetchone()
            candidate = (
                predecessor[0]
                if predecessor is not None
                else (stream_items[0].fact.when if len(stream_items) > 1 else None)
            )
            if candidate is not None:
                previous = newly_evictable.get(fact_type)
                if previous is None or candidate < previous:
                    newly_evictable[fact_type] = candidate
        connection.executemany(
            "INSERT INTO cycle_event_operations_v1 VALUES (?, ?, ?, ?, ?)",
            ((*key, self.run_id, self.marker.cycle_id) for key in new_operations),
        ).close()
        for fact_type, (count, size) in added.items():
            connection.execute(
                """INSERT INTO fact_type_retention_counters_v1 VALUES (?, ?, ?)
                   ON CONFLICT(fact_type) DO UPDATE SET
                     record_count = record_count + excluded.record_count,
                     record_bytes = record_bytes + excluded.record_bytes""",
                (fact_type, count, size),
            ).close()
            connection.execute(
                "UPDATE fact_store_retention_v1 SET record_bytes = record_bytes + ? WHERE id = 1",
                (size,),
            ).close()
        new_keys = {(fact_type, operation_id) for fact_type, operation_id, _ in new_operations}
        for item in effective:
            key = _append_once_key(item)
            if key is None or key not in new_keys or item.notification is None:
                continue
            value = item.fact.value
            assert isinstance(value, OperationalEventValue)
            connection.execute(
                """INSERT INTO notification_outbox_v1
                   (notification_kind, operation_id, phase, intent, notification_key,
                    created_at, updated_at) VALUES (?, ?, 'ready', NULL, ?, ?, ?)""",
                (
                    key[0],
                    key[1],
                    value.notification_key,
                    self.marker.completed_at,
                    self.marker.completed_at,
                ),
            ).close()
            terminal_phase = item.notification.terminal_phase
            if terminal_phase is not None:
                connection.execute(
                    """UPDATE notification_outbox_v1 SET phase = ?
                       WHERE notification_kind = ? AND operation_id = ?""",
                    (terminal_phase, *key),
                ).close()
        connection.executemany(
            """INSERT INTO cycle_facts_v1
               (run_id, cycle_id, ordinal, kind, fact_bytes) VALUES (?, ?, ?, ?, ?)""",
            (
                (self.run_id, self.marker.cycle_id, ordinal, kind, encoded)
                for ordinal, kind, encoded in expected
            ),
        ).close()
        connection.execute(
            """INSERT INTO cycle_commit_markers_v1 (run_id, cycle_id, completed_at)
               VALUES (?, ?, ?)""",
            (self.run_id, self.marker.cycle_id, self.marker.completed_at),
        ).close()
        return CycleBatchResult(
            self.run_id,
            self.marker,
            True,
            tuple(sorted(newly_evictable.items())),
            count_due_types(connection),
            watermark_due(connection),
        )


def probe_cycle_batch(
    connection: Connection, operation: CycleFactBatchWrite
) -> Literal["absent", "exact"]:
    """Read a prior cycle transaction without writing an evicted fact again.

    Only an exact batch proves the earlier fact/marker write. Absence permits a
    separate loss-declaration path; partial or conflicting rows fail closed.
    The caller must still bind the probe to the original worker outcome and
    settle its accounting obligations through a matched trusted callback.
    """
    CycleFactBatchWrite.__post_init__(operation)
    _transaction(connection)
    cursor = connection.execute(
        """SELECT completed_at FROM cycle_commit_markers_v1
           WHERE run_id = ? AND cycle_id = ?""",
        (operation.run_id, operation.marker.cycle_id),
    )
    try:
        stored_marker = cursor.fetchone()
    finally:
        cursor.close()
    cursor = connection.execute(
        """SELECT ordinal, kind, fact_bytes FROM cycle_facts_v1
           WHERE run_id = ? AND cycle_id = ? ORDER BY ordinal""",
        (operation.run_id, operation.marker.cycle_id),
    )
    try:
        stored_facts = tuple(cursor)
    finally:
        cursor.close()
    if stored_marker is None and not stored_facts:
        return "absent"
    effective, _ = _effective_items(
        connection, operation.run_id, operation.marker.cycle_id, operation.items
    )
    expected = tuple(
        (item.candidate.order.ordinal, item.candidate.kind, item.encoded) for item in effective
    )
    if stored_marker == (operation.marker.completed_at,) and stored_facts == expected:
        return "exact"
    raise ValueError("Cycle probe found conflicting or partial durable rows")


def compose_loss_free_cycle(
    run_id: str,
    completed: CompletedCycleBoundary,
    items: tuple[PreparedPendingFact, ...],
    *,
    completed_at: EvidenceInstant,
) -> CycleFactBatchWrite:
    """Compose a sealed allocator boundary only when every append is present.

    A gap requires future loss/audit continuity composition, not a fabricated
    success. No queue mutation, source authority, write or receipt is produced.
    """
    intake = completed.input_barrier
    CycleInputBarrier.__post_init__(intake)
    # Defensive validation also avoids iterating a huge fabricated ordinal range.
    final = CycleInputBarrier(intake.cycle_id, intake.when, completed.max_append_ordinal)
    if final.max_append_ordinal < intake.max_append_ordinal:
        raise ValueError("Full cycle boundary cannot precede its intake")
    operation = CycleFactBatchWrite(run_id, CycleCommitMarker(intake.cycle_id, completed_at), items)
    if len(items) != final.max_append_ordinal:
        raise ValueError("Loss-free cycle must include every allocated append")
    for ordinal, item in enumerate(items, 1):
        if item.candidate.order.ordinal != ordinal:
            raise ValueError("Loss-free cycle append sequence has an omission")
        if item.fact.when > intake.when:
            raise ValueError("Cycle fact instant follows its coordinator boundary")
    return operation
