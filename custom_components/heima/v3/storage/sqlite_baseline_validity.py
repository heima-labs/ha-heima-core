"""Durable per-key recovery seed references after global queue invalidation."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.location import location_key_json
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.queue_loss import GlobalQueueLoss
from ..runtime.state_acceptance import AppendOrder
from .sqlite_global_queue_loss import _epoch_id, _transaction


def prepare_baseline_validity_schema(connection: Connection) -> None:
    """Stage compact key-to-fact references in the writer transaction."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS state_baseline_seeds_v1 (
            fact_type TEXT NOT NULL CHECK(fact_type <> ''),
            where_key TEXT NOT NULL CHECK(where_key <> ''),
            epoch_id TEXT NOT NULL,
            invalidation_cycle_id INTEGER NOT NULL,
            invalidation_ordinal INTEGER NOT NULL CHECK(invalidation_ordinal >= 1),
            seed_run_id TEXT NOT NULL CHECK(seed_run_id <> ''),
            seed_cycle_id INTEGER NOT NULL,
            seed_ordinal INTEGER NOT NULL CHECK(seed_ordinal >= 1),
            PRIMARY KEY(fact_type, where_key)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS state_baseline_seed_history_v1 (
            epoch_id TEXT NOT NULL CHECK(epoch_id <> ''),
            fact_type TEXT NOT NULL CHECK(fact_type <> ''),
            where_key TEXT NOT NULL CHECK(where_key <> ''),
            invalidation_cycle_id INTEGER NOT NULL,
            invalidation_ordinal INTEGER NOT NULL CHECK(invalidation_ordinal >= 1),
            seed_run_id TEXT NOT NULL CHECK(seed_run_id <> ''),
            seed_cycle_id INTEGER NOT NULL,
            seed_ordinal INTEGER NOT NULL CHECK(seed_ordinal >= 1),
            PRIMARY KEY(epoch_id, fact_type, where_key)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class BaselineSeedWrite:
    """Reference an exact cycle state fact; never duplicate its payload.

    Compose after or with CycleFactBatchWrite in the same ordered transaction.
    The successful SQL result remains a candidate until the writer's matched
    COMMIT settlement. This is validity metadata, not a live-state mutation.
    """

    epoch_id: str
    expected_loss: GlobalQueueLoss
    run_id: str
    item: PreparedPendingFact

    def __post_init__(self) -> None:
        _epoch_id(self.epoch_id)
        _epoch_id(self.run_id)
        GlobalQueueLoss.__post_init__(self.expected_loss)
        if self.item.candidate.kind != "state":
            raise ValueError("Only a state assertion can seed a baseline")
        order = self.item.candidate.order
        invalidation = self.expected_loss.invalidation_order
        if (order.cycle_id, order.ordinal) <= (
            invalidation.cycle_id,
            invalidation.ordinal,
        ):
            raise ValueError("Baseline seed must follow global invalidation")
        if self.item.fact.when < self.expected_loss.invalidated_at:
            raise ValueError("Baseline seed instant predates invalidation")

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        _transaction(connection)
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal
               FROM global_queue_loss_epochs_v1
               ORDER BY invalidation_cycle_id DESC, invalidation_ordinal DESC LIMIT 1"""
        )
        try:
            latest = cursor.fetchone()
        finally:
            cursor.close()
        expected_epoch = (
            self.epoch_id,
            self.expected_loss.first_lost_at,
            self.expected_loss.last_lost_at,
            self.expected_loss.invalidated_at,
            self.expected_loss.invalidation_order.cycle_id,
            self.expected_loss.invalidation_order.ordinal,
        )
        if latest != expected_epoch:
            raise ValueError("Baseline seed has a stale or missing global invalidation")
        order = self.item.candidate.order
        cursor = connection.execute(
            """SELECT f.kind, f.fact_bytes FROM cycle_facts_v1 AS f
               JOIN cycle_commit_markers_v1 AS m
                 ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
               WHERE f.run_id = ? AND f.cycle_id = ? AND f.ordinal = ?""",
            (self.run_id, order.cycle_id, order.ordinal),
        )
        try:
            stored_fact = cursor.fetchone()
        finally:
            cursor.close()
        if stored_fact != ("state", self.item.encoded):
            raise ValueError("Baseline seed lacks its exact committed state fact")
        key = fact_identity_key(self.item.fact)
        identity = (key.fact_type, location_key_json(key.where))
        desired = (
            self.epoch_id,
            self.expected_loss.invalidation_order.cycle_id,
            self.expected_loss.invalidation_order.ordinal,
            self.run_id,
            order.cycle_id,
            order.ordinal,
        )
        historical = (
            self.epoch_id,
            *identity,
            *desired[1:],
        )
        cursor = connection.execute(
            """SELECT invalidation_cycle_id, invalidation_ordinal,
                      seed_run_id, seed_cycle_id, seed_ordinal
               FROM state_baseline_seed_history_v1
               WHERE epoch_id = ? AND fact_type = ? AND where_key = ?""",
            (self.epoch_id, *identity),
        )
        try:
            earliest = cursor.fetchone()
        finally:
            cursor.close()
        history_changed = False
        if earliest is not None:
            old_invalidation = (earliest[0], earliest[1])
            new_invalidation = desired[1:3]
            if new_invalidation < old_invalidation:
                raise ValueError("Historical seed invalidation cannot regress")
            if new_invalidation == old_invalidation:
                old_seed = (earliest[3], earliest[4])
                new_seed = (order.cycle_id, order.ordinal)
                if new_seed == old_seed and earliest[2:] != desired[3:]:
                    raise ValueError("One historical seed position has conflicting validity")
                history_changed = new_seed < old_seed
            else:
                history_changed = True
        else:
            history_changed = True
        if history_changed:
            connection.execute(
                """INSERT INTO state_baseline_seed_history_v1
                   (epoch_id, fact_type, where_key, invalidation_cycle_id,
                    invalidation_ordinal, seed_run_id, seed_cycle_id, seed_ordinal)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(epoch_id, fact_type, where_key) DO UPDATE SET
                     invalidation_cycle_id = excluded.invalidation_cycle_id,
                     invalidation_ordinal = excluded.invalidation_ordinal,
                     seed_run_id = excluded.seed_run_id,
                     seed_cycle_id = excluded.seed_cycle_id,
                     seed_ordinal = excluded.seed_ordinal""",
                historical,
            ).close()
        cursor = connection.execute(
            """SELECT epoch_id, invalidation_cycle_id, invalidation_ordinal,
                      seed_run_id, seed_cycle_id, seed_ordinal
               FROM state_baseline_seeds_v1 WHERE fact_type = ? AND where_key = ?""",
            identity,
        )
        try:
            old = cursor.fetchone()
        finally:
            cursor.close()
        if old is not None:
            old_position = (old[4], old[5])
            new_position = (order.cycle_id, order.ordinal)
            if new_position < old_position:
                return history_changed
            if new_position == old_position:
                if old != desired:
                    raise ValueError("One baseline position has conflicting validity")
                return history_changed
        connection.execute(
            """INSERT INTO state_baseline_seeds_v1
               (fact_type, where_key, epoch_id, invalidation_cycle_id,
                invalidation_ordinal, seed_run_id, seed_cycle_id, seed_ordinal)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(fact_type, where_key) DO UPDATE SET
                 epoch_id = excluded.epoch_id,
                 invalidation_cycle_id = excluded.invalidation_cycle_id,
                 invalidation_ordinal = excluded.invalidation_ordinal,
                 seed_run_id = excluded.seed_run_id,
                 seed_cycle_id = excluded.seed_cycle_id,
                 seed_ordinal = excluded.seed_ordinal""",
            (*identity, *desired),
        ).close()
        return True


def read_current_baseline_identity_keys(
    connection: Connection,
    latest: tuple[str, GlobalQueueLoss] | None,
) -> frozenset[tuple[str, str]]:
    """Restore only committed keys matching the latest invalidation generation."""
    _transaction(connection)
    if latest is None:
        return frozenset()
    epoch_id, loss = latest
    cursor = connection.execute(
        """SELECT s.fact_type, s.where_key FROM state_baseline_seeds_v1 AS s
           JOIN cycle_facts_v1 AS f ON f.run_id = s.seed_run_id
             AND f.cycle_id = s.seed_cycle_id AND f.ordinal = s.seed_ordinal
           JOIN cycle_commit_markers_v1 AS m ON m.run_id = f.run_id
             AND m.cycle_id = f.cycle_id
           WHERE s.epoch_id = ? AND s.invalidation_cycle_id = ?
             AND s.invalidation_ordinal = ? AND f.kind = 'state'""",
        (
            epoch_id,
            loss.invalidation_order.cycle_id,
            loss.invalidation_order.ordinal,
        ),
    )
    try:
        return frozenset((row[0], row[1]) for row in cursor)
    finally:
        cursor.close()


def baseline_seed_current(connection: Connection, key: FactIdentityKey) -> bool:
    """Check durable seed generation for one key, without claiming source coverage."""
    _transaction(connection)
    cursor = connection.execute(
        """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                  invalidation_cycle_id, invalidation_ordinal
           FROM global_queue_loss_epochs_v1
           ORDER BY invalidation_cycle_id DESC, invalidation_ordinal DESC LIMIT 1"""
    )
    try:
        latest = cursor.fetchone()
    finally:
        cursor.close()
    if latest is None:
        return False
    GlobalQueueLoss(latest[1], latest[2], latest[3], AppendOrder(latest[4], latest[5]))
    cursor = connection.execute(
        """SELECT s.epoch_id, s.invalidation_cycle_id, s.invalidation_ordinal,
                  s.seed_cycle_id, s.seed_ordinal
           FROM state_baseline_seeds_v1 AS s
           JOIN cycle_facts_v1 AS f ON f.run_id = s.seed_run_id
             AND f.cycle_id = s.seed_cycle_id AND f.ordinal = s.seed_ordinal
           JOIN cycle_commit_markers_v1 AS m ON m.run_id = f.run_id
             AND m.cycle_id = f.cycle_id
           WHERE s.fact_type = ? AND s.where_key = ? AND f.kind = 'state'""",
        (key.fact_type, location_key_json(key.where)),
    )
    try:
        seed = cursor.fetchone()
    finally:
        cursor.close()
    return (
        seed is not None
        and seed[:3] == (latest[0], latest[4], latest[5])
        and (seed[3], seed[4]) > (latest[4], latest[5])
    )
