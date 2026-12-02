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
    fact: HouseFact | None
    order: tuple[str, int, int]
    phase: Literal["ready", "delivered"]


def read_ready_outbox(
    connection: Connection,
    notification_kind: str | None = None,
    operation_ids: tuple[str, ...] | None = None,
    include_delivered: bool = True,
) -> tuple[ReadyOutboxRecord, ...]:
    if not connection.in_transaction:
        raise RuntimeError("Outbox read requires an explicit transaction")
    if (
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'notification_outbox_v1'"
        ).fetchone()
        is None
    ):
        return ()
    if operation_ids == ():
        return ()
    filters = ["o.phase IN ('ready', 'delivered')" if include_delivered else "o.phase = 'ready'"]
    parameters: list[str] = []
    if notification_kind is not None:
        filters.append("o.notification_kind = ?")
        parameters.append(notification_kind)
    if operation_ids is not None:
        filters.append(f"o.operation_id IN ({','.join('?' for _ in operation_ids)})")
        parameters.extend(operation_ids)
    filters.append("(f.run_id IS NULL OR m.run_id IS NOT NULL)")
    rows = connection.execute(
        f"""SELECT o.notification_kind, o.operation_id, f.fact_bytes,
                  f.cycle_id, f.ordinal, o.phase
           FROM notification_outbox_v1 AS o
           LEFT JOIN cycle_event_operations_v1 AS e
             ON e.fact_type = o.notification_kind AND e.operation_id = o.operation_id
           LEFT JOIN cycle_facts_v1 AS f
             ON f.run_id = e.run_id AND f.cycle_id = e.cycle_id AND f.kind = 'event'
             AND CASE WHEN json_valid(f.fact_bytes)
               THEN json_extract(f.fact_bytes, '$.fact.fact_type') = o.notification_kind
                AND json_extract(f.fact_bytes, '$.fact.value.context.operation_id') = o.operation_id
               ELSE 0 END
           LEFT JOIN cycle_commit_markers_v1 AS m
             ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
           WHERE {" AND ".join(filters)}""",
        parameters,
    ).fetchall()
    records = []
    for kind, operation_id, fact_bytes, cycle_id, ordinal, phase in rows:

        def decode_value(fact_type: str, value: object) -> object:
            if fact_type != kind or not isinstance(value, dict):
                raise ValueError("Notification audit fact has the wrong value")
            return OperationalEventValue(**value)

        try:
            fact = (
                decode_queued_fact(fact_bytes, value_decoder=decode_value).fact
                if fact_bytes is not None
                else None
            )
        except TypeError, ValueError:
            fact = None
        records.append(
            ReadyOutboxRecord(
                kind,
                operation_id,
                fact,
                (fact.when, cycle_id, ordinal) if fact is not None else ("9999", 0, 0),
                phase,
            )
        )
    return tuple(sorted(records, key=lambda record: record.order))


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
