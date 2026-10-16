"""Durable stream identity and ordinary overflow intervals, for composed writes."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.location import location_key_json
from ..runtime.queue_loss import (
    LossStreamBinding,
    StreamQueueLoss,
    validate_loss_stream_bindings,
)


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Queue loss SQL requires an explicit transaction")


def prepare_queue_loss_schema(connection: Connection) -> None:
    """Stage both tables in the writer's transaction before admitting losses."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS loss_stream_bindings_v1 (
            stream_ref TEXT PRIMARY KEY NOT NULL CHECK(stream_ref <> ''),
            kind TEXT NOT NULL CHECK(kind IN ('state', 'event')),
            fact_type TEXT NOT NULL CHECK(fact_type <> ''),
            where_key TEXT NOT NULL CHECK(where_key <> ''),
            UNIQUE(kind, fact_type, where_key)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS stream_queue_losses_v1 (
            stream_ref TEXT NOT NULL,
            first_lost_at TEXT NOT NULL,
            last_lost_at TEXT NOT NULL,
            PRIMARY KEY(stream_ref, first_lost_at, last_lost_at)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class LossBindingWrite:
    """Persist a bijective source reference; exact replay is a no-op."""

    bindings: tuple[LossStreamBinding, ...]

    def __post_init__(self) -> None:
        validate_loss_stream_bindings(self.bindings)

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        _transaction(connection)
        inserted = False
        for binding in self.bindings:
            LossStreamBinding.__post_init__(binding)
            expected = (
                binding.stream_ref,
                binding.kind,
                binding.fact_type,
                location_key_json(binding.where),
            )
            cursor = connection.execute(
                """SELECT stream_ref, kind, fact_type, where_key FROM loss_stream_bindings_v1
                   WHERE stream_ref = ? OR (kind = ? AND fact_type = ? AND where_key = ?)""",
                expected,
            )
            try:
                existing = tuple(cursor)
            finally:
                cursor.close()
            if existing:
                if existing != (expected,):
                    raise ValueError("Loss stream reference conflicts with durable binding")
                continue
            connection.execute(
                """INSERT INTO loss_stream_bindings_v1
                   (stream_ref, kind, fact_type, where_key) VALUES (?, ?, ?, ?)""",
                expected,
            ).close()
            inserted = True
        return inserted


@dataclass(frozen=True, slots=True)
class StreamLossWrite:
    """Append an immutable loss interval after its source reference is durable.

    Exact intervals replay without a new row. An extended pending interval can
    append a wider overlapping row; coverage consumers take the union. This
    operation does not acknowledge the queue or certify a watermark.
    """

    losses: tuple[StreamQueueLoss, ...]

    def __post_init__(self) -> None:
        if type(self.losses) is not tuple:
            raise TypeError("Stream loss writes require an immutable snapshot")
        for loss in self.losses:
            if type(loss) is not StreamQueueLoss:
                raise TypeError("Stream loss writes require concrete markers")
            StreamQueueLoss.__post_init__(loss)

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        _transaction(connection)
        inserted = False
        for loss in self.losses:
            cursor = connection.execute(
                "SELECT 1 FROM loss_stream_bindings_v1 WHERE stream_ref = ?",
                (loss.stream_ref,),
            )
            try:
                bound = cursor.fetchone() is not None
            finally:
                cursor.close()
            if not bound:
                raise ValueError("Stream loss has no durable binding")
            cursor = connection.execute(
                """INSERT INTO stream_queue_losses_v1
                   (stream_ref, first_lost_at, last_lost_at) VALUES (?, ?, ?)
                   ON CONFLICT(stream_ref, first_lost_at, last_lost_at) DO NOTHING""",
                (loss.stream_ref, loss.first_lost_at, loss.last_lost_at),
            )
            try:
                inserted |= cursor.rowcount == 1
            finally:
                cursor.close()
        return inserted
