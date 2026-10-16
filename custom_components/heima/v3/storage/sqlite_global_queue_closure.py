"""Exact durable global-gap closure primitive; append-cut ownership is external."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.intake_evidence import CompleteIntakeEvidence
from ..runtime.queue_loss import GlobalQueueLoss
from .cycle_append_accounting import FullCycleAppendSnapshot
from .sqlite_global_queue_loss import _epoch_id, _transaction


def prepare_global_queue_closure_schema(connection: Connection) -> None:
    """Stage closure receipts in the same transaction as global epochs."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS global_queue_loss_closures_v1 (
            epoch_id TEXT PRIMARY KEY NOT NULL REFERENCES global_queue_loss_epochs_v1(epoch_id),
            intake_cycle_id INTEGER NOT NULL,
            intake_at TEXT NOT NULL,
            intake_ordinal INTEGER NOT NULL CHECK(intake_ordinal >= 0),
            completed_ordinal INTEGER NOT NULL CHECK(completed_ordinal >= intake_ordinal),
            generation_id TEXT NOT NULL,
            binding_count INTEGER NOT NULL CHECK(binding_count >= 0),
            availability_fingerprint TEXT NOT NULL,
            accounting_run_id TEXT NOT NULL,
            accounted_through INTEGER NOT NULL CHECK(accounted_through >= 0)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True, init=False)
class GlobalEpochClosureWrite:
    """Immutable SQL operation made from matched intake and accounted append proof.

    The producer must cut the fully accounted append boundary before dispatch.
    Later overflow belongs to a new epoch opened after this COMMIT. The SQL
    compare-and-set checks persisted loss only; this object alone is not a
    live closure authorization or a coverage watermark.
    """

    epoch_id: str
    expected_loss: GlobalQueueLoss
    receipt: tuple[str | int, ...]

    def __init__(self) -> None:
        raise TypeError("Build a closure from matched intake and accounting")

    def __call__(self, connection: Connection) -> bool:
        _transaction(connection)
        _epoch_id(self.epoch_id)
        GlobalQueueLoss.__post_init__(self.expected_loss)
        cursor = connection.execute(
            """SELECT epoch_id, first_lost_at, last_lost_at, invalidated_at,
                      invalidation_cycle_id, invalidation_ordinal, open_slot
               FROM global_queue_loss_epochs_v1 WHERE epoch_id = ? OR open_slot = 1""",
            (self.epoch_id,),
        )
        try:
            epochs = tuple(cursor)
        finally:
            cursor.close()
        expected = (
            self.epoch_id,
            self.expected_loss.first_lost_at,
            self.expected_loss.last_lost_at,
            self.expected_loss.invalidated_at,
            self.expected_loss.invalidation_order.cycle_id,
            self.expected_loss.invalidation_order.ordinal,
        )
        if len(epochs) != 1 or epochs[0][:6] != expected:
            raise ValueError("Global epoch changed or another epoch is open")
        cursor = connection.execute(
            "SELECT * FROM global_queue_loss_closures_v1 WHERE epoch_id = ?",
            (self.epoch_id,),
        )
        try:
            closures = tuple(cursor)
        finally:
            cursor.close()
        if epochs[0][6] is None:
            if closures == (self.receipt,):
                return False
            raise ValueError("Closed global epoch has a different or missing receipt")
        if epochs[0][6] != 1 or closures:
            raise ValueError("Open global epoch has invalid closure state")
        connection.execute(
            """INSERT INTO global_queue_loss_closures_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            self.receipt,
        ).close()
        cursor = connection.execute(
            """UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL
               WHERE epoch_id = ? AND open_slot = 1""",
            (self.epoch_id,),
        )
        try:
            if cursor.rowcount != 1:
                raise RuntimeError("Global epoch closure lost its open slot")
        finally:
            cursor.close()
        return True


def compose_global_epoch_closure(
    *,
    epoch_id: str,
    expected_loss: GlobalQueueLoss,
    intake: CompleteIntakeEvidence,
    snapshot: FullCycleAppendSnapshot,
    accounting_run_id: str,
    previously_accounted_through: int,
    inventory_complete: bool,
    producer_blocked_at: EvidenceInstant | None,
) -> GlobalEpochClosureWrite:
    """Capture one accountable completed-cycle boundary for an exact SQL CAS.

    Recompose after any changed loss at or before the completed boundary. The
    caller still owes a coordinator-owned append cut before dispatch and matched
    settlement. Admission of later work does not wait for this COMMIT.
    """
    _epoch_id(epoch_id)
    _epoch_id(accounting_run_id)
    if type(expected_loss) is not GlobalQueueLoss:
        raise TypeError("Closure requires a concrete global loss")
    GlobalQueueLoss.__post_init__(expected_loss)
    if type(intake) is not CompleteIntakeEvidence:
        raise TypeError("Closure requires complete intake evidence")
    if type(snapshot) is not FullCycleAppendSnapshot:
        raise TypeError("Closure requires a completed append snapshot")
    barrier = snapshot.completed.input_barrier
    if intake.barrier is not barrier:
        raise ValueError("Intake and completed cycle must share the original barrier")
    if barrier.cycle_id <= expected_loss.invalidation_order.cycle_id:
        raise ValueError("Closure intake must follow global invalidation cycle")
    if barrier.when <= expected_loss.last_lost_at or barrier.when <= expected_loss.invalidated_at:
        raise ValueError("Closure intake must follow every known global loss")
    if not snapshot.is_accounted(
        previously_accounted_through=previously_accounted_through,
        inventory_complete=inventory_complete,
        producer_blocked_at=producer_blocked_at,
    ):
        raise ValueError("Completed cycle has an unaccounted obligation")
    freeze_persisted_projection({"accounting_run_id": accounting_run_id})
    receipt: tuple[str | int, ...] = (
        epoch_id,
        barrier.cycle_id,
        barrier.when,
        barrier.max_append_ordinal,
        snapshot.completed.max_append_ordinal,
        intake.generation_id,
        intake.binding_count,
        intake.availability_fingerprint,
        accounting_run_id,
        snapshot.accounting.through_sequence,
    )
    operation = object.__new__(GlobalEpochClosureWrite)
    object.__setattr__(operation, "epoch_id", epoch_id)
    object.__setattr__(operation, "expected_loss", expected_loss)
    object.__setattr__(operation, "receipt", receipt)
    return operation
