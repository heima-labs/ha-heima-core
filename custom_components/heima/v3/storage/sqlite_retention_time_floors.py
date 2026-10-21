"""Durable high-water cutoffs for ordinary time-based pruning."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.fact_types import validate_fact_type
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.timing import Window
from .retention_time_floors import effective_retention_floor, effective_retention_window


def prepare_retention_time_floor_schema(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Retention floor schema requires an explicit transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS fact_type_time_pruning_v1 (
            fact_type TEXT PRIMARY KEY NOT NULL CHECK(fact_type <> ''),
            last_cutoff TEXT NOT NULL
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True)
class AdvanceTimePruningFloor:
    """Compose this high-water update with the corresponding time-prune DELETE."""

    fact_type: str
    cutoff: EvidenceInstant

    def __post_init__(self) -> None:
        validate_fact_type(self.fact_type)
        parse_instant(self.cutoff)

    def __call__(self, connection: Connection) -> None:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Time-pruning floor write requires an explicit transaction")
        connection.execute(
            """INSERT INTO fact_type_time_pruning_v1 (fact_type, last_cutoff)
               VALUES (?, ?)
               ON CONFLICT(fact_type) DO UPDATE SET last_cutoff = max(
                   fact_type_time_pruning_v1.last_cutoff, excluded.last_cutoff
               )""",
            (self.fact_type, self.cutoff),
        ).close()


@dataclass(frozen=True, slots=True)
class RetentionTypeWindow:
    fact_type: str
    requirements: tuple[Window, ...]

    def __post_init__(self) -> None:
        validate_fact_type(self.fact_type)
        effective_retention_window(self.requirements)


@dataclass(frozen=True, slots=True)
class ReadRetentionTimeFloors:
    now: EvidenceInstant
    types: tuple[RetentionTypeWindow, ...]

    def __post_init__(self) -> None:
        parse_instant(self.now)
        if type(self.types) is not tuple:
            raise TypeError("Retention type windows require immutable staging")
        seen: set[str] = set()
        for item in self.types:
            if type(item) is not RetentionTypeWindow:
                raise TypeError("Retention floor read requires concrete type windows")
            RetentionTypeWindow.__post_init__(item)
            if item.fact_type in seen:
                raise ValueError("Fact type has duplicate retention windows")
            seen.add(item.fact_type)

    def __call__(self, connection: Connection) -> tuple[tuple[str, EvidenceInstant], ...]:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Retention floor read requires an explicit transaction")
        result: list[tuple[str, EvidenceInstant]] = []
        for item in self.types:
            cursor = connection.execute(
                "SELECT last_cutoff FROM fact_type_time_pruning_v1 WHERE fact_type = ?",
                (item.fact_type,),
            )
            try:
                row = cursor.fetchone()
            finally:
                cursor.close()
            cutoff = None if row is None else row[0]
            result.append(
                (
                    item.fact_type,
                    effective_retention_floor(self.now, item.requirements, cutoff),
                )
            )
        return tuple(result)
