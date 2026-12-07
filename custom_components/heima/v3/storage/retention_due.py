"""Indexed time deadline and O(1) aggregate retention due reads."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.instants import EvidenceInstant
from ..contracts.timing import Window
from .indexed_retention import oldest_evictable
from .retention_time_floors import effective_retention_window
from .sqlite_cycle_batch import (
    DEFAULT_COUNT_CEILING,
    DEFAULT_WATERMARK_BYTES,
    count_due_types,
    watermark_due,
)
from .sqlite_retention_time_floors import RetentionTypeWindow


def evictable_instant(
    when: EvidenceInstant, requirements: tuple[Window, ...]
) -> EvidenceInstant | Unrepresentable:
    """First instant at which the strict time floor can evict a record."""
    return derive_instant(when, effective_retention_window(requirements), strictly_after=True)


def earliest_evictable_instants(
    connection: Connection, types: tuple[RetentionTypeWindow, ...]
) -> tuple[tuple[str, EvidenceInstant], ...]:
    """Return each type's first representable time-pruning deadline."""
    if not connection.in_transaction:
        raise RuntimeError("Retention due read requires an explicit transaction")
    result = []
    for item in types:
        RetentionTypeWindow.__post_init__(item)
        row = oldest_evictable(connection, item.fact_type)
        if row is None:
            continue
        instant = evictable_instant(row.when, item.requirements)
        if not isinstance(instant, Unrepresentable):
            result.append((item.fact_type, instant))
    return tuple(result)


@dataclass(frozen=True, slots=True)
class RetentionDue:
    count_types: tuple[str, ...]
    watermark: bool


def read_retention_due(
    connection: Connection,
    *,
    count_limit: int = DEFAULT_COUNT_CEILING,
    watermark_bytes: int = DEFAULT_WATERMARK_BYTES,
) -> RetentionDue:
    """Read only durable aggregate rows; independent of retained-record count."""
    if not connection.in_transaction:
        raise RuntimeError("Retention due read requires an explicit transaction")
    return RetentionDue(
        count_due_types(connection, count_limit), watermark_due(connection, watermark_bytes)
    )
