"""Atomic ordinary time pruning with the latest state record protected."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from .queued_fact_codec import FactValueDecoder
from .retained_fact_inventory import read_retained_facts
from .retention_time_floors import effective_retention_floor
from .sqlite_retention_time_floors import AdvanceTimePruningFloor, RetentionTypeWindow


@dataclass(frozen=True, slots=True)
class TimePruneResult:
    deleted_by_type: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class PruneExpiredFacts:
    """Background operation; caller stages the registered per-type needs.

    One transaction selects every committed record of each requested type,
    protects its latest state per FactIdentityKey, deletes eligible older
    records, and advances the type's durable cutoff only after a deletion.
    Count/global maintenance and associated early-pruning markers are separate.
    """

    now: EvidenceInstant
    types: tuple[RetentionTypeWindow, ...]
    value_decoder: FactValueDecoder

    def __post_init__(self) -> None:
        parse_instant(self.now)
        if type(self.types) is not tuple:
            raise TypeError("Time pruning requires staged immutable type windows")
        seen: set[str] = set()
        for item in self.types:
            if type(item) is not RetentionTypeWindow:
                raise TypeError("Time pruning requires concrete type windows")
            RetentionTypeWindow.__post_init__(item)
            if item.fact_type in seen:
                raise ValueError("Time pruning has duplicate fact types")
            seen.add(item.fact_type)
        if not callable(self.value_decoder):
            raise TypeError("Time pruning requires a staged fact-value decoder")

    def __call__(self, connection: Connection) -> TimePruneResult:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Time pruning requires an explicit transaction")
        result: list[tuple[str, int]] = []
        for item in self.types:
            cutoff = effective_retention_floor(self.now, item.requirements, None)
            rows = read_retained_facts(connection, item.fact_type, self.value_decoder)
            latest: dict[tuple[str, object], tuple[EvidenceInstant, int, int, str]] = {}
            for row in rows:
                if row.kind != "state":
                    continue
                key = (row.fact.fact_type, row.fact.where)
                order = row.chronology
                previous = latest.get(key)
                if previous is None or order > previous:
                    latest[key] = order
            victims = []
            for row in rows:
                if row.fact.when >= cutoff:
                    continue
                if (
                    row.kind == "state"
                    and latest[(row.fact.fact_type, row.fact.where)] == row.chronology
                ):
                    continue
                victims.append(row.position)
            if victims:
                connection.executemany(
                    "DELETE FROM cycle_facts_v1 WHERE run_id = ? AND cycle_id = ? AND ordinal = ?",
                    victims,
                ).close()
                AdvanceTimePruningFloor(item.fact_type, cutoff)(connection)
            result.append((item.fact_type, len(victims)))
        return TimePruneResult(tuple(result))
