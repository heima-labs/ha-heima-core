"""Measure the retained fact table and indexes for watermark maintenance."""

from sqlite3 import Connection

DEFAULT_WATERMARK_BYTES = 512 * 1024 * 1024


def fact_store_bytes(connection: Connection) -> int:
    """Measure retained fact table and all its B-tree indexes via SQLite dbstat.

    A SQLite build without dbstat fails this maintenance operation closed; it
    must not guess a smaller footprint from payload bytes alone.
    """
    if not connection.in_transaction:
        raise RuntimeError("Fact-store measurement requires an explicit transaction")
    cursor = connection.execute("PRAGMA index_list(cycle_facts_v1)")
    try:
        indexes = tuple(row[1] for row in cursor)
    finally:
        cursor.close()
    names = ("cycle_facts_v1", *indexes)
    placeholders = ",".join("?" for _ in names)
    cursor = connection.execute(
        f"SELECT coalesce(sum(pgsize), 0) FROM dbstat WHERE name IN ({placeholders})", names
    )
    try:
        total = cursor.fetchone()
    finally:
        cursor.close()
    if total is None or type(total[0]) is not int or total[0] <= 0:
        raise ValueError("Fact-store page measurement is unavailable")
    return total[0]
