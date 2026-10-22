"""Durable hard-crash interruption opening from the SQLite continuity watermark."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.intake_evidence import CompleteIntakeEvidence
from .accounting_inventory import OrderlyDrainProof
from .continuity_accounting import ContinuityAccountingBarrier
from .sqlite_clean_shutdown import (
    CleanCycleMarker,
    CleanSnapshotRow,
    consume_clean_cycle_marker,
    prepare_clean_shutdown_schema,
)


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Process interruption SQL requires an explicit transaction")


def prepare_process_interruption_schema(connection: Connection) -> None:
    """Stage one open process gap and durable closure identity per interruption."""
    _transaction(connection)
    prepare_clean_shutdown_schema(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS process_interruptions_v1 (
            interruption_id INTEGER PRIMARY KEY,
            start_at TEXT,
            closed_at TEXT,
            closed_cycle_id INTEGER,
            open_slot INTEGER UNIQUE CHECK(open_slot = 1),
            CHECK (
                (open_slot IS 1 AND closed_at IS NULL AND closed_cycle_id IS NULL)
                OR (open_slot IS NULL AND closed_at IS NOT NULL AND closed_cycle_id IS NOT NULL)
            ),
            CHECK(start_at IS NULL OR closed_at IS NULL OR closed_at > start_at)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS process_interruption_closures_v1 (
            interruption_id INTEGER PRIMARY KEY,
            cycle_id INTEGER NOT NULL,
            intake_at TEXT NOT NULL,
            intake_ordinal INTEGER NOT NULL CHECK(intake_ordinal >= 0),
            generation_id TEXT NOT NULL,
            binding_count INTEGER NOT NULL CHECK(binding_count >= 0),
            availability_fingerprint TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS orderly_observation_stops_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            stopped_at TEXT NOT NULL,
            through_sequence INTEGER NOT NULL CHECK(through_sequence >= 0)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class OrderlyObservationStopResult:
    stopped_at: EvidenceInstant
    recorded: bool


@dataclass(frozen=True, slots=True, init=False)
class RecordOrderlyObservationStop:
    """One final process stop from a frozen all-written drain proof."""

    run_id: str
    proof: OrderlyDrainProof

    def __init__(self) -> None:
        raise TypeError("Compose an orderly stop from a drain proof")

    def __call__(self, connection: Connection) -> OrderlyObservationStopResult:
        _transaction(connection)
        barrier = self.proof.barrier
        cursor = connection.execute(
            "SELECT interruption_id FROM process_interruptions_v1 WHERE open_slot = 1"
        )
        try:
            if cursor.fetchone() is not None:
                raise ValueError("Orderly stop cannot replace an open interruption")
        finally:
            cursor.close()
        cursor = connection.execute(
            "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
        )
        try:
            watermark = cursor.fetchone()
        finally:
            cursor.close()
        if watermark is not None:
            parse_instant(watermark[0])
            if barrier.observed_at < watermark[0]:
                raise ValueError("Orderly stop precedes the durable watermark")
        identity = (self.run_id, barrier.observed_at, barrier.through_sequence)
        cursor = connection.execute(
            "SELECT run_id, stopped_at, through_sequence FROM orderly_observation_stops_v1 WHERE slot = 1"
        )
        try:
            stored = cursor.fetchone()
        finally:
            cursor.close()
        if stored is not None:
            if stored != identity:
                raise ValueError("Orderly stop conflicts with another final barrier")
            return OrderlyObservationStopResult(barrier.observed_at, False)
        connection.execute(
            "INSERT INTO orderly_observation_stops_v1 VALUES (1, ?, ?, ?)", identity
        ).close()
        return OrderlyObservationStopResult(barrier.observed_at, True)


def compose_orderly_observation_stop(
    run_id: str, proof: OrderlyDrainProof
) -> RecordOrderlyObservationStop:
    if type(run_id) is not str or not run_id:
        raise ValueError("Orderly stop requires a nonempty run ID")
    freeze_persisted_projection({"run_id": run_id})
    if type(proof) is not OrderlyDrainProof:
        raise TypeError("Orderly stop requires a concrete all-written drain proof")
    barrier = proof.barrier
    if type(barrier) is not ContinuityAccountingBarrier:
        raise TypeError("Orderly stop requires a concrete accounting barrier")
    ContinuityAccountingBarrier.__post_init__(barrier)
    operation = object.__new__(RecordOrderlyObservationStop)
    object.__setattr__(operation, "run_id", run_id)
    object.__setattr__(operation, "proof", proof)
    return operation


@dataclass(frozen=True, slots=True)
class ProcessInterruptionOpening:
    """Result only after the outer writer COMMIT; null start means unknown history."""

    interruption_id: int
    start_at: EvidenceInstant | None
    opened: bool
    consumed_clean_cycle: CleanCycleMarker | None = None
    consumed_snapshot_rows: tuple[CleanSnapshotRow, ...] = ()

    def __post_init__(self) -> None:
        if type(self.interruption_id) is not int or self.interruption_id < 1:
            raise ValueError("Process interruption requires a positive durable ID")
        if self.start_at is not None:
            parse_instant(self.start_at)
        if type(self.opened) is not bool:
            raise TypeError("Process interruption mutation status requires boolean")
        if self.consumed_clean_cycle is not None:
            if type(self.consumed_clean_cycle) is not CleanCycleMarker:
                raise TypeError("Consumed clean cycle requires a concrete marker")
            CleanCycleMarker.__post_init__(self.consumed_clean_cycle)
        if type(self.consumed_snapshot_rows) is not tuple or any(
            type(row) is not CleanSnapshotRow for row in self.consumed_snapshot_rows
        ):
            raise TypeError("Consumed clean snapshot rows must be immutable")
        if self.consumed_clean_cycle is None and self.consumed_snapshot_rows:
            raise ValueError("Clean snapshot rows require a consumed marker")


@dataclass(frozen=True, slots=True)
class OpenStartupInterruption:
    """Open once at startup from a valid stop or the last durable watermark.

    The caller must run this before historical reads can report complete. A
    missing watermark is an unknown start, never a fabricated observation time.
    Repeated failed startups preserve the same earliest open interruption.
    """

    def __call__(self, connection: Connection) -> ProcessInterruptionOpening:
        _transaction(connection)
        consumed = consume_clean_cycle_marker(connection)
        cursor = connection.execute(
            """SELECT interruption_id, start_at, closed_at, closed_cycle_id, open_slot
               FROM process_interruptions_v1 WHERE open_slot = 1"""
        )
        try:
            open_rows = tuple(cursor)
        finally:
            cursor.close()
        if len(open_rows) > 1:
            raise ValueError("Multiple open process interruptions")
        if open_rows:
            interruption_id, start_at, closed_at, closed_cycle_id, open_slot = open_rows[0]
            if open_slot != 1 or closed_at is not None or closed_cycle_id is not None:
                raise ValueError("Invalid open process interruption")
            cursor = connection.execute("SELECT slot FROM orderly_observation_stops_v1")
            try:
                if cursor.fetchone() is not None:
                    raise ValueError("An open interruption conflicts with an orderly stop")
            finally:
                cursor.close()
            return ProcessInterruptionOpening(interruption_id, start_at, False)
        cursor = connection.execute(
            "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
        )
        try:
            watermark = cursor.fetchone()
        finally:
            cursor.close()
        start_at = None if watermark is None else watermark[0]
        if start_at is not None:
            parse_instant(start_at)
        cursor = connection.execute(
            "SELECT stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1"
        )
        try:
            stop = cursor.fetchone()
        finally:
            cursor.close()
        if stop is not None:
            try:
                parse_instant(stop[0])
                if start_at is None or stop[0] >= start_at:
                    start_at = stop[0]
            except TypeError, ValueError:
                # A malformed stop is uncertain; use the hard-crash boundary.
                pass
            connection.execute("DELETE FROM orderly_observation_stops_v1 WHERE slot = 1").close()
        cursor = connection.execute(
            "INSERT INTO process_interruptions_v1 (start_at, open_slot) VALUES (?, 1)",
            (start_at,),
        )
        try:
            interruption_id = cursor.lastrowid
        finally:
            cursor.close()
        if interruption_id is None:
            raise RuntimeError("Process interruption insert returned no durable ID")
        return ProcessInterruptionOpening(
            interruption_id,
            start_at,
            True,
            None if consumed is None else consumed.marker,
            () if consumed is None else consumed.rows,
        )


# Retain the internal name used by the earlier hard-crash-only slice.
OpenHardCrashInterruption = OpenStartupInterruption


@dataclass(frozen=True, slots=True)
class ProcessInterruptionClosure:
    interruption_id: int
    closed_at: EvidenceInstant
    closed_cycle_id: int
    closed: bool


@dataclass(frozen=True, slots=True, init=False)
class CloseProcessInterruption:
    """Close the exact open gap from a complete, adapter-vetted fresh HA intake.

    The HA adapter still owns proof of freshness and active generation. A lost
    acknowledgement can replay this immutable request; another intake cannot.
    """

    opening: ProcessInterruptionOpening
    intake: CompleteIntakeEvidence

    def __init__(self, opening: ProcessInterruptionOpening, intake: CompleteIntakeEvidence) -> None:
        if type(opening) is not ProcessInterruptionOpening:
            raise TypeError("Closure requires a durable process opening")
        ProcessInterruptionOpening.__post_init__(opening)
        if type(intake) is not CompleteIntakeEvidence:
            raise TypeError("Closure requires complete intake evidence")
        if opening.start_at is not None and intake.barrier.when <= opening.start_at:
            raise ValueError("Closure intake must follow the process interruption start")
        object.__setattr__(self, "opening", opening)
        object.__setattr__(self, "intake", intake)

    def __call__(self, connection: Connection) -> ProcessInterruptionClosure:
        _transaction(connection)
        opening = self.opening
        barrier = self.intake.barrier
        identity = (
            barrier.cycle_id,
            barrier.when,
            barrier.max_append_ordinal,
            self.intake.generation_id,
            self.intake.binding_count,
            self.intake.availability_fingerprint,
        )
        cursor = connection.execute(
            """SELECT interruption_id, start_at, closed_at, closed_cycle_id, open_slot
               FROM process_interruptions_v1
               WHERE interruption_id = ? OR open_slot = 1""",
            (opening.interruption_id,),
        )
        try:
            rows = tuple(cursor)
        finally:
            cursor.close()
        if len(rows) != 1 or rows[0][0] != opening.interruption_id:
            raise ValueError("Process interruption closure conflicts with another open gap")
        _, start_at, closed_at, closed_cycle_id, open_slot = rows[0]
        if start_at != opening.start_at:
            raise ValueError("Process interruption start changed")
        cursor = connection.execute(
            """SELECT cycle_id, intake_at, intake_ordinal, generation_id,
                      binding_count, availability_fingerprint
               FROM process_interruption_closures_v1 WHERE interruption_id = ?""",
            (opening.interruption_id,),
        )
        try:
            receipt = cursor.fetchone()
        finally:
            cursor.close()
        if open_slot is None:
            if (
                closed_at != barrier.when
                or closed_cycle_id != barrier.cycle_id
                or receipt != identity
            ):
                raise ValueError("Process interruption closure conflicts with a different intake")
            return ProcessInterruptionClosure(
                opening.interruption_id, barrier.when, barrier.cycle_id, False
            )
        if (
            open_slot != 1
            or closed_at is not None
            or closed_cycle_id is not None
            or receipt is not None
        ):
            raise ValueError("Invalid open process interruption closure state")
        connection.execute(
            """INSERT INTO process_interruption_closures_v1 VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (opening.interruption_id, *identity),
        ).close()
        connection.execute(
            """UPDATE process_interruptions_v1
               SET closed_at = ?, closed_cycle_id = ?, open_slot = NULL
               WHERE interruption_id = ? AND open_slot = 1""",
            (barrier.when, barrier.cycle_id, opening.interruption_id),
        ).close()
        return ProcessInterruptionClosure(
            opening.interruption_id, barrier.when, barrier.cycle_id, True
        )
