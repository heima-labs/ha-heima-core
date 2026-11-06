"""Read one latest committed state record per exact identity at bootstrap."""

from sqlite3 import Connection

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.location import location_from_key_json
from .queued_fact_codec import LatestStateHeader, decode_latest_state_header


def read_latest_state_headers(connection: Connection) -> tuple[LatestStateHeader, ...]:
    """Return only latest state records; values need no active producer codec."""
    cursor = connection.execute(
        "SELECT fact_type, where_key FROM loss_stream_bindings_v1 WHERE kind = 'state'"
    )
    try:
        bindings = tuple(cursor)
    finally:
        cursor.close()
    latest: list[LatestStateHeader] = []
    for fact_type, where_key in bindings:
        where = location_from_key_json(where_key)
        projection = canonical_json_bytes(
            {
                "scope": where.scope,
                "room_id": where.room_id,
                "zone_id": where.zone_id,
                "room_ids": None if where.room_ids is None else sorted(where.room_ids),
            }
        ).decode("utf-8")
        cursor = connection.execute(
            """SELECT f.fact_bytes FROM cycle_facts_v1 AS f
               JOIN cycle_commit_markers_v1 AS m
                 ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
               WHERE f.kind = 'state'
                 AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
                 AND json_extract(f.fact_bytes, '$.fact.where') = ?
               ORDER BY json_extract(f.fact_bytes, '$.fact.when') DESC,
                        f.cycle_id DESC, f.ordinal DESC, f.run_id DESC LIMIT 1""",
            (fact_type, projection),
        )
        try:
            row = cursor.fetchone()
        finally:
            cursor.close()
        if row is not None:
            header = decode_latest_state_header(row[0])
            if header.key.fact_type != fact_type or header.key.where != where:
                raise ValueError("Latest state differs from its durable stream binding")
            latest.append(header)
    return tuple(latest)
