"""Accounted continuity watermark SQL; not an inventory, coverage or recovery proof."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import freeze_persisted_projection
from .continuity_accounting import (
    ContinuityAccountingBarrier,
    DurabilityRange,
    continuity_barrier_accounted,
)


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Continuity watermark SQL requires an explicit transaction")


def _observed_at(when: EvidenceInstant) -> None:
    parse_instant(when)
    freeze_persisted_projection({"observed_at": when})


def prepare_continuity_watermark_schema(connection: Connection) -> None:
    """Prepare versioned internal metadata via the worker, with no implicit commit."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS continuity_watermark_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            observed_at TEXT NOT NULL
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class ContinuityWatermarkResult:
    """Candidate until COMMIT; advanced is this operation's actual mutation only."""

    observed_at: EvidenceInstant
    advanced: bool

    def __post_init__(self) -> None:
        _observed_at(self.observed_at)
        if type(self.advanced) is not bool:
            raise TypeError("Watermark advance result requires a boolean")


@dataclass(frozen=True, slots=True)
class ContinuityWatermarkWrite:
    """Trusted owner's proposed observation boundary, not evidence of accounting.

    Compose through compose_accounted_watermark with matched complete-prefix proof.
    A direct constructor validates shape only. The host must retain the original
    intent for uncertain-commit retry and publish only after writer.run succeeds.
    No process-local accounting sequence is persisted as cross-run evidence.
    """

    observed_at: EvidenceInstant

    def __post_init__(self) -> None:
        _observed_at(self.observed_at)

    def __call__(self, connection: Connection) -> ContinuityWatermarkResult:
        self.__post_init__()
        _transaction(connection)
        cursor = connection.execute(
            "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
        )
        try:
            row = cursor.fetchone()
        finally:
            cursor.close()
        if row is not None:
            # Existing storage must be valid evidence; never normalize corrupted
            # metadata or let a stale/older observation move the durable boundary.
            stored = row[0]
            _observed_at(stored)
            if self.observed_at < stored:
                raise ValueError("Continuity watermark cannot regress")
            if self.observed_at == stored:
                return ContinuityWatermarkResult(self.observed_at, False)
        connection.execute(
            """INSERT INTO continuity_watermark_v1 (slot, observed_at) VALUES (1, ?)
               ON CONFLICT(slot) DO UPDATE SET observed_at = excluded.observed_at""",
            (self.observed_at,),
        ).close()
        return ContinuityWatermarkResult(self.observed_at, True)


def compose_accounted_watermark(
    barrier: ContinuityAccountingBarrier,
    ranges: tuple[DurabilityRange, ...],
    *,
    previously_accounted_through: int,
    inventory_complete: bool,
    producer_blocked_at: EvidenceInstant | None,
) -> ContinuityWatermarkWrite | None:
    """No operation for unresolved accounting; malformed proof still rejects.

    Inputs belong to one trusted coordinator's accounting namespace and include
    independent audits/continuity items, not just intake/fact append ordinals.
    Written/loss_declared outcomes already require matched durable receipts.
    A watermark cannot heal a declared gap, validate a baseline, or close an epoch.
    """
    if not isinstance(barrier, ContinuityAccountingBarrier):
        raise TypeError("Watermark composition requires an accounting barrier")
    # Own one observation for both checking and construction, matching the
    # accounting gate's defensive handling of reconstructed/subclass inputs.
    barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)
    if not continuity_barrier_accounted(
        barrier,
        ranges,
        previously_accounted_through=previously_accounted_through,
        inventory_complete=inventory_complete,
        producer_blocked_at=producer_blocked_at,
    ):
        return None
    return ContinuityWatermarkWrite(barrier.observed_at)
