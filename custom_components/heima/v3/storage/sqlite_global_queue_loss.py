"""One durable open global overflow epoch and monotonic invalidation boundary."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.payloads import freeze_persisted_projection
from ..runtime.queue_loss import GlobalQueueLoss
from ..runtime.state_acceptance import AppendOrder


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Global loss SQL requires an explicit transaction")


def _epoch_id(value: str) -> None:
    if not value:
        raise ValueError("Global loss epoch id must be nonempty")
    freeze_persisted_projection({"epoch_id": value})


def prepare_global_queue_loss_schema(connection: Connection) -> None:
    """Stage global metadata inside the same writer transaction as other tables."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS global_queue_loss_epochs_v1 (
            epoch_id TEXT PRIMARY KEY NOT NULL CHECK(epoch_id <> ''),
            first_lost_at TEXT NOT NULL,
            last_lost_at TEXT NOT NULL,
            invalidated_at TEXT NOT NULL,
            invalidation_cycle_id INTEGER NOT NULL,
            invalidation_ordinal INTEGER NOT NULL CHECK(invalidation_ordinal >= 1),
            open_slot INTEGER UNIQUE CHECK(open_slot = 1)
        ) STRICT"""
    ).close()


def read_open_global_epoch(
    connection: Connection,
) -> tuple[str, GlobalQueueLoss] | None:
    """Read and validate the sole durable open epoch for active queue recovery."""
    _transaction(connection)
    cursor = connection.execute(
        """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                  invalidation_cycle_id, invalidation_ordinal
           FROM global_queue_loss_epochs_v1 WHERE open_slot = 1"""
    )
    try:
        row = cursor.fetchone()
    finally:
        cursor.close()
    if row is None:
        return None
    epoch_id = row[0]
    _epoch_id(epoch_id)
    return epoch_id, GlobalQueueLoss(
        row[1], row[2], row[3], AppendOrder(row[4], row[5])
    )


def read_latest_global_epoch(
    connection: Connection,
) -> tuple[str, GlobalQueueLoss] | None:
    """Retain the latest invalidation after closure for progressive baseline recovery."""
    _transaction(connection)
    cursor = connection.execute(
        """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                  invalidation_cycle_id, invalidation_ordinal
           FROM global_queue_loss_epochs_v1
           ORDER BY invalidation_cycle_id DESC, invalidation_ordinal DESC LIMIT 1"""
    )
    try:
        row = cursor.fetchone()
    finally:
        cursor.close()
    if row is None:
        return None
    epoch_id = row[0]
    _epoch_id(epoch_id)
    return epoch_id, GlobalQueueLoss(
        row[1], row[2], row[3], AppendOrder(row[4], row[5])
    )


@dataclass(frozen=True, slots=True)
class GlobalEpochWrite:
    """Write the current snapshot under a stable owner-assigned epoch id.

    The owner keeps this id across uncertain retries and restart. `open_slot`
    permits only one open epoch; a future proof-bearing closure can clear it in
    the same transaction as its closure metadata. This operation cannot close.
    """

    epoch_id: str
    marker: GlobalQueueLoss

    def __post_init__(self) -> None:
        _epoch_id(self.epoch_id)
        GlobalQueueLoss.__post_init__(self.marker)

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        _transaction(connection)
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal, open_slot
               FROM global_queue_loss_epochs_v1 WHERE epoch_id = ? OR open_slot = 1""",
            (self.epoch_id,),
        )
        try:
            rows = tuple(cursor)
        finally:
            cursor.close()
        expected = (
            self.epoch_id,
            self.marker.first_lost_at,
            self.marker.last_lost_at,
            self.marker.invalidated_at,
            self.marker.invalidation_order.cycle_id,
            self.marker.invalidation_order.ordinal,
            1,
        )
        if not rows:
            cursor = connection.execute(
                """SELECT invalidation_cycle_id, invalidation_ordinal
                   FROM global_queue_loss_epochs_v1
                   ORDER BY invalidation_cycle_id DESC, invalidation_ordinal DESC LIMIT 1"""
            )
            try:
                previous = cursor.fetchone()
            finally:
                cursor.close()
            if previous is not None and (expected[4], expected[5]) <= previous:
                raise ValueError(
                    "New global epoch must follow every earlier invalidation"
                )
            connection.execute(
                """INSERT INTO global_queue_loss_epochs_v1
                   (epoch_id, first_lost_at, last_lost_at, invalidated_at,
                    invalidation_cycle_id, invalidation_ordinal, open_slot)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                expected,
            ).close()
            return True
        if len(rows) != 1 or rows[0][0] != self.epoch_id or rows[0][6] != 1:
            raise ValueError("Another global epoch is open or this epoch is closed")
        stored = rows[0]
        # A stored row is evidence, not a trusted in-memory marker. Corrupt
        # metadata must not become the base for an apparently valid extension.
        GlobalQueueLoss(
            stored[1], stored[2], stored[3], AppendOrder(stored[4], stored[5])
        )
        if stored == expected:
            return False
        old_position = (stored[4], stored[5])
        new_position = (expected[4], expected[5])
        if (
            expected[1] > stored[1]
            or expected[2] < stored[2]
            or new_position < old_position
        ):
            raise ValueError("Global loss extent or invalidation cannot regress")
        if new_position == old_position and expected[3] != stored[3]:
            raise ValueError("One global invalidation position has one instant")
        if new_position > old_position:
            if new_position[0] == old_position[0] and expected[3] < stored[3]:
                raise ValueError(
                    "One cycle's global invalidation instant cannot regress"
                )
            if new_position[0] > old_position[0] and expected[3] <= stored[3]:
                raise ValueError(
                    "Later global invalidation cycle requires a later instant"
                )
            if expected[3] < expected[2]:
                raise ValueError("New invalidation cannot predate known losses")
        connection.execute(
            """UPDATE global_queue_loss_epochs_v1 SET first_lost_at = ?,
               last_lost_at = ?, invalidated_at = ?, invalidation_cycle_id = ?,
               invalidation_ordinal = ? WHERE epoch_id = ? AND open_slot = 1""",
            (
                expected[1],
                expected[2],
                expected[3],
                expected[4],
                expected[5],
                self.epoch_id,
            ),
        ).close()
        return True
