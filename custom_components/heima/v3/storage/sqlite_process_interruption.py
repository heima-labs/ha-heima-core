"""Durable hard-crash interruption opening from the SQLite continuity watermark."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Process interruption SQL requires an explicit transaction")


def prepare_process_interruption_schema(connection: Connection) -> None:
    """Stage one open process gap and durable closure identity per interruption."""
    _transaction(connection)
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


@dataclass(frozen=True, slots=True)
class ProcessInterruptionOpening:
    """Result only after the outer writer COMMIT; null start means unknown history."""

    interruption_id: int
    start_at: EvidenceInstant | None
    opened: bool

    def __post_init__(self) -> None:
        if type(self.interruption_id) is not int or self.interruption_id < 1:
            raise ValueError("Process interruption requires a positive durable ID")
        if self.start_at is not None:
            parse_instant(self.start_at)
        if type(self.opened) is not bool:
            raise TypeError("Process interruption mutation status requires boolean")


@dataclass(frozen=True, slots=True)
class OpenHardCrashInterruption:
    """Open once at startup, reading the last acknowledged watermark in SQL.

    The caller must run this before historical reads can report complete. A
    missing watermark is an unknown start, never a fabricated observation time.
    Repeated failed startups preserve the same earliest open interruption.
    """

    def __call__(self, connection: Connection) -> ProcessInterruptionOpening:
        _transaction(connection)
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
            "INSERT INTO process_interruptions_v1 (start_at, open_slot) VALUES (?, 1)",
            (start_at,),
        )
        try:
            interruption_id = cursor.lastrowid
        finally:
            cursor.close()
        if interruption_id is None:
            raise RuntimeError("Process interruption insert returned no durable ID")
        return ProcessInterruptionOpening(interruption_id, start_at, True)
