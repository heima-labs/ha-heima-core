"""Background global fact-store watermark pruning with protected latest state."""

from dataclasses import dataclass
from sqlite3 import Connection

from .queued_fact_codec import FactValueDecoder
from .retained_fact_inventory import RetainedFactRow, read_retained_facts
from .sqlite_retention_markers import EarlyPruningMarker, EarlyPruningWrite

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


@dataclass(frozen=True, slots=True)
class GlobalWatermarkResult:
    before_bytes: int
    after_bytes: int
    deleted: int
    remaining_above_watermark: bool
    protected_only: bool


@dataclass(frozen=True, slots=True)
class EnforceGlobalWatermark:
    """Run after time/count maintenance, never on the evaluation path.

    Delete globally oldest evictable facts until the physical fact-store
    table-plus-index footprint is at/below the watermark or no eligible fact
    remains. Each deletion and its stream marker share this transaction.
    """

    value_decoder: FactValueDecoder
    watermark_bytes: int = DEFAULT_WATERMARK_BYTES

    def __post_init__(self) -> None:
        if not callable(self.value_decoder):
            raise TypeError("Global retention requires a staged value decoder")
        if (
            type(self.watermark_bytes) is not int
            or not 1 <= self.watermark_bytes <= DEFAULT_WATERMARK_BYTES
        ):
            raise ValueError("Global retention watermark must be within 512 MiB")

    def __call__(self, connection: Connection) -> GlobalWatermarkResult:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Global retention requires an explicit transaction")
        before = fact_store_bytes(connection)
        if before <= self.watermark_bytes:
            return GlobalWatermarkResult(before, before, 0, False, False)
        rows = read_retained_facts(connection, None, self.value_decoder)
        latest: dict[tuple[str, object], RetainedFactRow] = {}
        for row in rows:
            if row.kind != "state":
                continue
            key = (row.fact.fact_type, row.fact.where)
            previous = latest.get(key)
            if previous is None or row.chronology > previous.chronology:
                latest[key] = row
        eligible = sorted(
            (
                row
                for row in rows
                if row.kind == "event"
                or row.position != latest[(row.fact.fact_type, row.fact.where)].position
            ),
            key=lambda row: row.chronology,
        )
        victims: list[RetainedFactRow] = []
        after = before
        for row in eligible:
            if after <= self.watermark_bytes:
                break
            connection.execute(
                "DELETE FROM cycle_facts_v1 WHERE run_id = ? AND cycle_id = ? AND ordinal = ?",
                row.position,
            ).close()
            victims.append(row)
            after = fact_store_bytes(connection)
        if victims:
            EarlyPruningWrite(
                tuple(EarlyPruningMarker(row.stream_ref, row.fact.when) for row in victims)
            )(connection)
        remaining = after > self.watermark_bytes
        protected_only = remaining and len(victims) == len(eligible) and len(rows) > len(victims)
        return GlobalWatermarkResult(before, after, len(victims), remaining, protected_only)
