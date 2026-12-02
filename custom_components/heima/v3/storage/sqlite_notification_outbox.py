"""Atomic notification outbox records and later delivery transitions."""

from collections.abc import Mapping
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.operational_event import OperationalEventValue
from .queued_fact_codec import decode_queued_fact
from .retained_fact_inventory import RetainedFactRow

type OutboxPhase = Literal["prepared", "ready", "delivered", "retired"]


def prepare_notification_outbox_schema(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Outbox schema requires an explicit transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS notification_outbox_v1 (
            notification_kind TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            phase TEXT NOT NULL CHECK(phase IN ('prepared', 'ready', 'delivered', 'retired')),
            intent BLOB,
            notification_key TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (notification_kind, operation_id)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class ReadyOutboxRecord:
    notification_kind: str
    operation_id: str


def read_ready_outbox(connection: Connection) -> tuple[ReadyOutboxRecord, ...]:
    if not connection.in_transaction:
        raise RuntimeError("Outbox read requires an explicit transaction")
    return tuple(
        ReadyOutboxRecord(kind, operation_id)
        for kind, operation_id in connection.execute(
            """SELECT notification_kind, operation_id
               FROM notification_outbox_v1 WHERE phase = 'ready' ORDER BY created_at, operation_id"""
        )
    )


def read_notification_fact(
    connection: Connection, notification_kind: str, operation_id: str
) -> HouseFact | None:
    """Find the committed audit fact that protects this ready outbox row."""
    if not connection.in_transaction:
        raise RuntimeError("Notification fact read requires an explicit transaction")
    rows = connection.execute(
        """SELECT f.fact_bytes FROM cycle_facts_v1 AS f
           JOIN cycle_commit_markers_v1 AS m
             ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
           WHERE f.kind = 'event'
             AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
             AND json_extract(f.fact_bytes, '$.fact.value.context.operation_id') = ?""",
        (notification_kind, operation_id),
    ).fetchall()
    if not rows:
        return None
    if len(rows) != 1:
        raise ValueError("Notification audit fact is not unique")

    def decode_value(fact_type: str, value: object) -> object:
        if fact_type != notification_kind or not isinstance(value, dict):
            raise ValueError("Notification audit fact has the wrong value")
        return OperationalEventValue(**value)

    fact = decode_queued_fact(rows[0][0], value_decoder=decode_value).fact
    value = fact.value
    if (
        fact.fact_type != notification_kind
        or not isinstance(value, OperationalEventValue)
        or value.context["operation_id"] != operation_id
    ):
        raise ValueError("Notification audit fact changed identity")
    return fact


def read_outbox_phases(
    connection: Connection, notification_kind: str, operation_ids: tuple[str, ...]
) -> dict[str, OutboxPhase]:
    if not connection.in_transaction:
        raise RuntimeError("Outbox read requires an explicit transaction")
    if not operation_ids:
        return {}
    placeholders = ",".join("?" for _ in operation_ids)
    return {
        operation_id: phase
        for operation_id, phase in connection.execute(
            "SELECT operation_id, phase FROM notification_outbox_v1 "
            f"WHERE notification_kind = ? AND operation_id IN ({placeholders})",
            (notification_kind, *operation_ids),
        )
    }


@dataclass(frozen=True, slots=True)
class TransitionOutboxRecord:
    notification_kind: str
    operation_id: str
    phase: Literal["delivered", "retired"]
    updated_at: EvidenceInstant

    def __post_init__(self) -> None:
        if not self.notification_kind or not self.operation_id:
            raise ValueError("Outbox transition needs an identity")
        if self.phase not in ("delivered", "retired"):
            raise ValueError("Outbox transition needs a terminal phase")
        parse_instant(self.updated_at)

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Outbox transition requires an explicit transaction")
        row = connection.execute(
            "SELECT phase FROM notification_outbox_v1 WHERE notification_kind = ? AND operation_id = ?",
            (self.notification_kind, self.operation_id),
        ).fetchone()
        if row is None:
            raise ValueError("Outbox record is missing")
        if row[0] == self.phase:
            return False
        if row[0] != "ready":
            raise ValueError("Outbox record cannot make this transition")
        connection.execute(
            """UPDATE notification_outbox_v1 SET phase = ?, updated_at = ?
               WHERE notification_kind = ? AND operation_id = ?""",
            (self.phase, self.updated_at, self.notification_kind, self.operation_id),
        ).close()
        return True


def ready_outbox_protects_fact(
    connection: Connection, notification_kind: str, operation_id: object
) -> bool:
    if not isinstance(operation_id, str):
        return False
    return (
        connection.execute(
            """SELECT 1 FROM notification_outbox_v1
               WHERE notification_kind = ? AND operation_id = ? AND phase = 'ready'""",
            (notification_kind, operation_id),
        ).fetchone()
        is not None
    )


def ready_outbox_protects_row(connection: Connection, row: RetainedFactRow) -> bool:
    value = row.fact.value
    if isinstance(value, Mapping):
        context = value.get("context")
    elif isinstance(value, OperationalEventValue):
        context = value.context
    else:
        return False
    return isinstance(context, Mapping) and ready_outbox_protects_fact(
        connection, row.fact.fact_type, context.get("operation_id")
    )
