"""Per-fact-type hard count ceiling with stream-scoped loss evidence."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.fact_types import validate_fact_type
from .queued_fact_codec import FactValueDecoder
from .retained_fact_inventory import RetainedFactRow, read_retained_facts
from .sqlite_retention_markers import EarlyPruningMarker, EarlyPruningWrite

DEFAULT_COUNT_CEILING = 50_000


@dataclass(frozen=True, slots=True)
class CountPruneTypeResult:
    fact_type: str
    deleted: int
    protected_over_ceiling: bool


@dataclass(frozen=True, slots=True)
class EnforceCountCeilings:
    """Run after ordinary time pruning, in a background transaction.

    A stricter limit is permitted for diagnostics/tests. No limit above the
    specified 50,000 records can be staged. The protected latest state for
    every key survives even if cardinality alone exceeds the ceiling.
    """

    fact_types: tuple[str, ...]
    value_decoder: FactValueDecoder
    limit: int = DEFAULT_COUNT_CEILING

    def __post_init__(self) -> None:
        if type(self.fact_types) is not tuple:
            raise TypeError("Count pruning requires immutable fact types")
        if len(set(self.fact_types)) != len(self.fact_types):
            raise ValueError("Count pruning has duplicate fact types")
        for fact_type in self.fact_types:
            validate_fact_type(fact_type)
        if not callable(self.value_decoder):
            raise TypeError("Count pruning requires a staged value decoder")
        if type(self.limit) is not int or not 1 <= self.limit <= DEFAULT_COUNT_CEILING:
            raise ValueError("Count ceiling must be between 1 and 50,000")

    def __call__(self, connection: Connection) -> tuple[CountPruneTypeResult, ...]:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Count pruning requires an explicit transaction")
        results = []
        for fact_type in self.fact_types:
            rows = read_retained_facts(connection, fact_type, self.value_decoder)
            excess = max(0, len(rows) - self.limit)
            if excess == 0:
                results.append(CountPruneTypeResult(fact_type, 0, False))
                continue
            latest: dict[tuple[str, object], RetainedFactRow] = {}
            for row in rows:
                if row.kind != "state":
                    continue
                key = (row.fact.fact_type, row.fact.where)
                previous = latest.get(key)
                if previous is None or row.chronology > previous.chronology:
                    latest[key] = row
            eligible = sorted(
                (
                    row
                    for row in rows
                    if row.kind == "event"
                    or row.position != latest[(row.fact.fact_type, row.fact.where)].position
                ),
                key=lambda row: row.chronology,
            )
            victims = eligible[:excess]
            if victims:
                connection.executemany(
                    "DELETE FROM cycle_facts_v1 WHERE run_id = ? AND cycle_id = ? AND ordinal = ?",
                    (row.position for row in victims),
                ).close()
                EarlyPruningWrite(
                    tuple(EarlyPruningMarker(row.stream_ref, row.fact.when) for row in victims)
                )(connection)
            results.append(
                CountPruneTypeResult(fact_type, len(victims), len(rows) - len(victims) > self.limit)
            )
        return tuple(results)
