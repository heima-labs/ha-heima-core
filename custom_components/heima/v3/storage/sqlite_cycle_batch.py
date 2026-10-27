"""Atomic cycle facts/marker SQL; host owns sealing, losses and receipt publication."""

from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal

from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.cycle_commit import CycleCommitMarker
from ..contracts.instants import EvidenceInstant
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.pending_facts import PreparedPendingFact
from ..runtime.state_acceptance import CompletedCycleBoundary


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Cycle batch SQL requires an explicit transaction")


def _namespace(run_id: str, marker: CycleCommitMarker) -> None:
    if type(run_id) is not str:
        raise TypeError("Cycle batch namespace requires a primitive string")
    if not run_id:
        raise ValueError("Cycle batch namespace must be nonempty")
    if type(marker) is not CycleCommitMarker:
        raise TypeError("Cycle batch requires a completed-cycle marker")
    CycleCommitMarker.__post_init__(marker)
    freeze_persisted_projection(
        {"run_id": run_id, "cycle_id": marker.cycle_id, "completed_at": marker.completed_at}
    )


def prepare_cycle_batch_schema(connection: Connection) -> None:
    """Compose inside worker-owned storage staging; no implicit COMMIT."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS cycle_commit_markers_v1 (
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL,
            completed_at TEXT NOT NULL,
            PRIMARY KEY (run_id, cycle_id)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS cycle_facts_v1 (
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL,
            ordinal INTEGER NOT NULL CHECK(ordinal >= 1),
            kind TEXT NOT NULL CHECK(kind IN ('state', 'event')),
            fact_bytes BLOB NOT NULL,
            PRIMARY KEY (run_id, cycle_id, ordinal)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class CycleBatchResult:
    """Candidate until COMMIT; inserted concerns this operation, not other writes."""

    run_id: str
    marker: CycleCommitMarker
    inserted: bool

    def __post_init__(self) -> None:
        _namespace(self.run_id, self.marker)
        if type(self.inserted) is not bool:
            raise TypeError("Cycle insertion result requires a boolean")


@dataclass(frozen=True, slots=True)
class CycleFactBatchWrite:
    """One cycle's original prepared references; no duplicate payload encoding.

    Caller proves full end-of-cycle boundary, independently accounts audit/losses
    and composes other required metadata before dispatch. This shape is not that
    proof, a clean shutdown, a latest-value validity claim or a queue receipt.
    """

    run_id: str
    marker: CycleCommitMarker
    items: tuple[PreparedPendingFact, ...]

    def __post_init__(self) -> None:
        _namespace(self.run_id, self.marker)
        if type(self.items) is not tuple:
            raise TypeError("Cycle batch requires immutable prepared fact references")
        previous_ordinal = 0
        previous_when = None
        for item in self.items:
            if type(item) is not PreparedPendingFact:
                raise TypeError("Cycle batch requires concrete prepared facts")
            if item.candidate.order.cycle_id != self.marker.cycle_id:
                raise ValueError("Cycle fact belongs to another cycle")
            if item.candidate.order.ordinal <= previous_ordinal:
                raise ValueError("Cycle facts must preserve strict append order")
            if previous_when is not None:
                if item.fact.when < previous_when:
                    raise ValueError("Cycle fact instant regresses within the cycle")
            previous_ordinal = item.candidate.order.ordinal
            previous_when = item.fact.when

    def __call__(self, connection: Connection) -> CycleBatchResult:
        self.__post_init__()
        _transaction(connection)
        cursor = connection.execute(
            """SELECT completed_at FROM cycle_commit_markers_v1
               WHERE run_id = ? AND cycle_id = ?""",
            (self.run_id, self.marker.cycle_id),
        )
        try:
            stored_marker = cursor.fetchone()
        finally:
            cursor.close()
        cursor = connection.execute(
            """SELECT ordinal, kind, fact_bytes FROM cycle_facts_v1
               WHERE run_id = ? AND cycle_id = ? ORDER BY ordinal""",
            (self.run_id, self.marker.cycle_id),
        )
        try:
            stored_facts = tuple(cursor)
        finally:
            cursor.close()
        expected = tuple(
            (item.candidate.order.ordinal, item.candidate.kind, item.encoded) for item in self.items
        )
        if stored_marker is not None:
            if stored_marker != (self.marker.completed_at,):
                raise ValueError("Committed cycle already has a different completion instant")
            if stored_facts != expected:
                raise ValueError("Committed cycle already has a different fact batch")
            return CycleBatchResult(self.run_id, self.marker, False)
        if stored_facts:
            raise ValueError("Unmarked cycle already contains facts")
        connection.executemany(
            """INSERT INTO cycle_facts_v1
               (run_id, cycle_id, ordinal, kind, fact_bytes) VALUES (?, ?, ?, ?, ?)""",
            (
                (self.run_id, self.marker.cycle_id, ordinal, kind, encoded)
                for ordinal, kind, encoded in expected
            ),
        ).close()
        connection.execute(
            """INSERT INTO cycle_commit_markers_v1 (run_id, cycle_id, completed_at)
               VALUES (?, ?, ?)""",
            (self.run_id, self.marker.cycle_id, self.marker.completed_at),
        ).close()
        return CycleBatchResult(self.run_id, self.marker, True)


def probe_cycle_batch(
    connection: Connection, operation: CycleFactBatchWrite
) -> Literal["absent", "exact"]:
    """Read a prior cycle transaction without writing an evicted fact again.

    Only an exact batch proves the earlier fact/marker write. Absence permits a
    separate loss-declaration path; partial or conflicting rows fail closed.
    The caller must still bind the probe to the original worker outcome and
    settle its accounting obligations through a matched trusted callback.
    """
    if type(operation) is not CycleFactBatchWrite:
        raise TypeError("Cycle probe requires the original batch write")
    CycleFactBatchWrite.__post_init__(operation)
    _transaction(connection)
    cursor = connection.execute(
        """SELECT completed_at FROM cycle_commit_markers_v1
           WHERE run_id = ? AND cycle_id = ?""",
        (operation.run_id, operation.marker.cycle_id),
    )
    try:
        stored_marker = cursor.fetchone()
    finally:
        cursor.close()
    cursor = connection.execute(
        """SELECT ordinal, kind, fact_bytes FROM cycle_facts_v1
           WHERE run_id = ? AND cycle_id = ? ORDER BY ordinal""",
        (operation.run_id, operation.marker.cycle_id),
    )
    try:
        stored_facts = tuple(cursor)
    finally:
        cursor.close()
    if stored_marker is None and not stored_facts:
        return "absent"
    expected = tuple(
        (item.candidate.order.ordinal, item.candidate.kind, item.encoded)
        for item in operation.items
    )
    if stored_marker == (operation.marker.completed_at,) and stored_facts == expected:
        return "exact"
    raise ValueError("Cycle probe found conflicting or partial durable rows")


def compose_loss_free_cycle(
    run_id: str,
    completed: CompletedCycleBoundary,
    items: tuple[PreparedPendingFact, ...],
    *,
    completed_at: EvidenceInstant,
) -> CycleFactBatchWrite:
    """Compose a sealed allocator boundary only when every append is present.

    A gap requires future loss/audit continuity composition, not a fabricated
    success. No queue mutation, source authority, write or receipt is produced.
    """
    if type(completed) is not CompletedCycleBoundary:
        raise TypeError("Cycle composition requires the coordinator's full completion boundary")
    intake = completed.input_barrier
    if type(intake) is not CycleInputBarrier:
        raise TypeError("Completed cycle requires a concrete intake barrier")
    CycleInputBarrier.__post_init__(intake)
    # Defensive validation also avoids iterating a huge fabricated ordinal range.
    final = CycleInputBarrier(intake.cycle_id, intake.when, completed.max_append_ordinal)
    if final.max_append_ordinal < intake.max_append_ordinal:
        raise ValueError("Full cycle boundary cannot precede its intake")
    operation = CycleFactBatchWrite(run_id, CycleCommitMarker(intake.cycle_id, completed_at), items)
    if len(items) != final.max_append_ordinal:
        raise ValueError("Loss-free cycle must include every allocated append")
    for ordinal, item in enumerate(items, 1):
        if item.candidate.order.ordinal != ordinal:
            raise ValueError("Loss-free cycle append sequence has an omission")
        if item.fact.when > intake.when:
            raise ValueError("Cycle fact instant follows its coordinator boundary")
    return operation
