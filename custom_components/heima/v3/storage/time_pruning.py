"""Atomic ordinary time pruning with the latest state record protected."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_key_json
from ..runtime.state_acceptance import AppendOrder
from .queued_fact_codec import FactValueDecoder, decode_queued_fact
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
            rows = self._rows(connection, item.fact_type)
            latest: dict[tuple[str, object], tuple[EvidenceInstant, int, int, str]] = {}
            for run_id, cycle_id, ordinal, kind, fact in rows:
                if kind != "state":
                    continue
                key = (fact.fact_type, fact.where)
                order = (fact.when, cycle_id, ordinal, run_id)
                previous = latest.get(key)
                if previous is None or order > previous:
                    latest[key] = order
            victims = []
            for run_id, cycle_id, ordinal, kind, fact in rows:
                if fact.when >= cutoff:
                    continue
                if kind == "state" and latest[(fact.fact_type, fact.where)] == (
                    fact.when,
                    cycle_id,
                    ordinal,
                    run_id,
                ):
                    continue
                victims.append((run_id, cycle_id, ordinal))
            if victims:
                connection.executemany(
                    "DELETE FROM cycle_facts_v1 WHERE run_id = ? AND cycle_id = ? AND ordinal = ?",
                    victims,
                ).close()
                AdvanceTimePruningFloor(item.fact_type, cutoff)(connection)
            result.append((item.fact_type, len(victims)))
        return TimePruneResult(tuple(result))

    def _rows(
        self, connection: Connection, fact_type: str
    ) -> tuple[tuple[str, int, int, str, HouseFact], ...]:
        cursor = connection.execute(
            """SELECT f.run_id, f.cycle_id, f.ordinal, f.kind, f.fact_bytes, m.completed_at
               FROM cycle_facts_v1 AS f
               LEFT JOIN cycle_commit_markers_v1 AS m
                 ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
               WHERE json_extract(f.fact_bytes, '$.fact.fact_type') = ?""",
            (fact_type,),
        )
        try:
            raw = tuple(cursor)
        finally:
            cursor.close()
        rows = []
        for run_id, cycle_id, ordinal, kind, encoded, completed_at in raw:
            if (
                type(run_id) is not str
                or not run_id
                or type(cycle_id) is not int
                or type(ordinal) is not int
                or type(kind) is not str
                or kind not in ("state", "event")
                or type(encoded) is not bytes
                or type(completed_at) is not str
            ):
                raise ValueError("Time pruning found an unmarked or malformed fact")
            decoded = decode_queued_fact(encoded, value_decoder=self.value_decoder)
            if (
                decoded.order != AppendOrder(cycle_id, ordinal)
                or decoded.fact.fact_type != fact_type
                or decoded.fact.when != completed_at
            ):
                raise ValueError("Time pruning found a conflicting fact or cycle marker")
            cursor = connection.execute(
                """SELECT kind FROM loss_stream_bindings_v1
                   WHERE fact_type = ? AND where_key = ?""",
                (fact_type, location_key_json(decoded.fact.where)),
            )
            try:
                binding = cursor.fetchone()
            finally:
                cursor.close()
            if binding != (kind,):
                raise ValueError("Time pruning found an unbound or mismatched fact kind")
            rows.append((run_id, cycle_id, ordinal, kind, decoded.fact))
        return tuple(rows)
