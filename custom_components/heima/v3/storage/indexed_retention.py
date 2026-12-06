"""Indexed, stream-scoped record selection for retention maintenance."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant
from ..contracts.location import location_from_key_json
from .history_record_selection import _where_projection


@dataclass(frozen=True, slots=True)
class EvictableRow:
    stream_ref: str
    fact_type: str
    when: EvidenceInstant
    run_id: str
    cycle_id: int
    ordinal: int
    size: int

    @property
    def chronology(self) -> tuple[EvidenceInstant, int, int, str]:
        return (self.when, self.cycle_id, self.ordinal, self.run_id)


def _bindings(
    connection: Connection,
    fact_type: str | None = None,
    after_stream_ref: str | None = None,
    fact_types: tuple[str, ...] | None = None,
):
    query = "SELECT stream_ref, kind, fact_type, where_key FROM loss_stream_bindings_v1"
    conditions = []
    args = []
    if fact_type is not None:
        conditions.append("fact_type = ?")
        args.append(fact_type)
    if fact_types is not None:
        if not fact_types:
            return
        conditions.append(f"fact_type IN ({','.join('?' for _ in fact_types)})")
        args.extend(fact_types)
    if after_stream_ref is not None:
        conditions.append("stream_ref > ?")
        args.append(after_stream_ref)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY stream_ref"
    for stream_ref, kind, type_name, where_key in connection.execute(query, args):
        yield stream_ref, kind, type_name, _where_projection(location_from_key_json(where_key))


def _first_stream_row(
    connection: Connection,
    binding: tuple[str, str, str, str],
    cutoff: EvidenceInstant | None = None,
) -> EvictableRow | None:
    stream_ref, kind, fact_type, where = binding
    latest = None
    if kind == "state":
        latest = connection.execute(
            """SELECT rowid FROM cycle_facts_v1
               WHERE kind = ? AND json_extract(fact_bytes, '$.fact.fact_type') = ?
                 AND json_extract(fact_bytes, '$.fact.where') = ?
               ORDER BY json_extract(fact_bytes, '$.fact.when') DESC,
                        cycle_id DESC, ordinal DESC, run_id DESC LIMIT 1""",
            (kind, fact_type, where),
        ).fetchone()
    args: tuple[object, ...] = (kind, fact_type, where)
    cutoff_clause = ""
    if cutoff is not None:
        cutoff_clause = "AND json_extract(f.fact_bytes, '$.fact.when') < ?"
        args += (cutoff,)
    latest_clause = ""
    if latest is not None:
        latest_clause = "AND f.rowid <> ?"
        args += (latest[0],)
    row = connection.execute(
        f"""SELECT json_extract(f.fact_bytes, '$.fact.when'),
                   f.run_id, f.cycle_id, f.ordinal, length(f.fact_bytes)
            FROM cycle_facts_v1 AS f
            WHERE f.kind = ? AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
              AND json_extract(f.fact_bytes, '$.fact.where') = ?
              {cutoff_clause} {latest_clause}
              AND NOT EXISTS (
                SELECT 1 FROM cycle_event_operations_v1 AS e
                  INDEXED BY cycle_event_operations_by_cycle_v1
                JOIN notification_outbox_v1 AS o
                  ON o.notification_kind = e.fact_type AND o.operation_id = e.operation_id
                WHERE e.run_id = f.run_id AND e.cycle_id = f.cycle_id
                  AND e.fact_type = ? AND f.kind = 'event' AND o.phase = 'ready'
                  AND json_extract(f.fact_bytes, '$.fact.value.context.operation_id') = e.operation_id
              )
            ORDER BY json_extract(f.fact_bytes, '$.fact.when'),
                     f.cycle_id, f.ordinal, f.run_id LIMIT 1""",
        (*args, fact_type),
    ).fetchone()
    if row is None:
        return None
    when, run_id, cycle_id, ordinal, size = row
    return EvictableRow(stream_ref, fact_type, when, run_id, cycle_id, ordinal, size)


def oldest_evictable(
    connection: Connection, fact_type: str | None = None, cutoff: EvidenceInstant | None = None
) -> EvictableRow | None:
    """Seek the oldest eligible row of each bound stream; never decode values."""
    if not connection.in_transaction:
        raise RuntimeError("Retention selection requires an explicit transaction")
    oldest = None
    for binding in _bindings(connection, fact_type):
        candidate = _first_stream_row(connection, binding, cutoff)
        if candidate is not None and (oldest is None or candidate.chronology < oldest.chronology):
            oldest = candidate
    return oldest


def oldest_two_evictable(
    connection: Connection, fact_type: str | None = None
) -> tuple[EvictableRow | None, EvictableRow | None]:
    """Return the oldest head and its closest competing stream head in one pass."""
    if not connection.in_transaction:
        raise RuntimeError("Retention selection requires an explicit transaction")
    oldest = None
    competing = None
    for binding in _bindings(connection, fact_type):
        candidate = _first_stream_row(connection, binding)
        if candidate is None:
            continue
        if oldest is None or candidate.chronology < oldest.chronology:
            competing = oldest
            oldest = candidate
        elif competing is None or candidate.chronology < competing.chronology:
            competing = candidate
    return oldest, competing


def first_expired_stream(
    connection: Connection,
    cutoffs: dict[str, EvidenceInstant],
    after_stream_ref: str | None,
) -> EvictableRow | None:
    """Find the next expired stream in binding order without wrapping."""
    if not connection.in_transaction:
        raise RuntimeError("Retention selection requires an explicit transaction")
    for binding in _bindings(
        connection, after_stream_ref=after_stream_ref, fact_types=tuple(cutoffs)
    ):
        cutoff = cutoffs[binding[2]]
        row = _first_stream_row(connection, binding, cutoff)
        if row is not None:
            return row
    return None


def oldest_in_stream(
    connection: Connection, stream_ref: str, cutoff: EvidenceInstant | None = None
) -> EvictableRow | None:
    row = connection.execute(
        "SELECT kind, fact_type, where_key FROM loss_stream_bindings_v1 WHERE stream_ref = ?",
        (stream_ref,),
    ).fetchone()
    if row is None:
        raise ValueError("Retention stream has no durable binding")
    kind, fact_type, where_key = row
    return _first_stream_row(
        connection,
        (stream_ref, kind, fact_type, _where_projection(location_from_key_json(where_key))),
        cutoff,
    )


def delete_evictable(connection: Connection, row: EvictableRow) -> None:
    """Remove a selected row and its aggregate counts in the caller's transaction."""
    deleted = connection.execute(
        "DELETE FROM cycle_facts_v1 WHERE run_id = ? AND cycle_id = ? AND ordinal = ?",
        (row.run_id, row.cycle_id, row.ordinal),
    )
    try:
        if deleted.rowcount != 1:
            raise ValueError("Selected retention row disappeared")
    finally:
        deleted.close()
    type_update = connection.execute(
        """UPDATE fact_type_retention_counters_v1
           SET record_count = record_count - 1, record_bytes = record_bytes - ?
           WHERE fact_type = ?""",
        (row.size, row.fact_type),
    )
    try:
        if type_update.rowcount != 1:
            raise ValueError("Retention type counter is missing")
    finally:
        type_update.close()
    store_update = connection.execute(
        "UPDATE fact_store_retention_v1 SET record_bytes = record_bytes - ? WHERE id = 1",
        (row.size,),
    )
    try:
        if store_update.rowcount != 1:
            raise ValueError("Retention store counter is missing")
    finally:
        store_update.close()
