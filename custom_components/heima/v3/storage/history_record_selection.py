"""Select committed durable state/event records by declared stream and time."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.history_intervals import HistoryInterval
from ..contracts.house_facts import HouseFact
from ..contracts.instants import validate_instant
from ..contracts.location import Location
from ..runtime.queue_loss import LossStreamBinding, validate_loss_stream_bindings
from ..runtime.state_acceptance import AppendOrder
from .queued_fact_codec import FactValueDecoder, decode_queued_fact


def prepare_history_query_index(connection: Connection) -> None:
    """Index existing and future canonical fact bytes without duplicating rows.

    This runs at storage staging, off the evaluation path. SQLite builds the
    index for previously committed V3 facts in the same schema transaction.
    A malformed JSON fact aborts staging instead of silently disappearing.
    """
    if not connection.in_transaction:
        raise RuntimeError("History index staging requires an explicit transaction")
    connection.execute(
        """CREATE INDEX IF NOT EXISTS cycle_facts_history_lookup_v1 ON cycle_facts_v1 (
            kind,
            json_extract(fact_bytes, '$.fact.fact_type'),
            json_extract(fact_bytes, '$.fact.where'),
            json_extract(fact_bytes, '$.fact.when'),
            cycle_id, ordinal, run_id
        )"""
    ).close()


def _where_projection(location: Location) -> str:
    Location.__post_init__(location)
    return canonical_json_bytes(
        {
            "scope": location.scope,
            "room_id": location.room_id,
            "zone_id": location.zone_id,
            "room_ids": None if location.room_ids is None else sorted(location.room_ids),
        }
    ).decode("utf-8")


@dataclass(frozen=True, slots=True)
class SelectedFact:
    fact: HouseFact
    order: AppendOrder
    run_id: str


@dataclass(frozen=True, slots=True)
class SelectedHistoryStream:
    binding: LossStreamBinding
    predecessor: SelectedFact | None
    records: tuple[SelectedFact, ...]


@dataclass(frozen=True, slots=True)
class ReadHistoryRecords:
    """Return records and state predecessor, without a coverage claim.

    The staged fact-value decoder restores named values. Retention and
    observation metadata must be assessed separately before a consumer may
    use the selection as complete history.
    """

    request: HistoryInterval
    required_streams: tuple[LossStreamBinding, ...]
    value_decoder: FactValueDecoder

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("History selection requires a bounded request")
        HistoryInterval.__post_init__(self.request)
        validate_loss_stream_bindings(self.required_streams)
        if not callable(self.value_decoder):
            raise TypeError("History selection requires a staged value decoder")

    def __call__(self, connection: Connection) -> tuple[SelectedHistoryStream, ...]:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("History selection requires an explicit transaction")
        cursor = connection.execute(
            """SELECT 1 FROM cycle_facts_v1 AS f
               LEFT JOIN cycle_commit_markers_v1 AS m
                 ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
               WHERE m.run_id IS NULL LIMIT 1"""
        )
        try:
            if cursor.fetchone() is not None:
                raise ValueError("Unmarked durable fact cannot enter history")
        finally:
            cursor.close()
        unique = {binding.stream_ref: binding for binding in self.required_streams}
        return tuple(self._stream(connection, binding) for binding in unique.values())

    def _stream(self, connection: Connection, binding: LossStreamBinding) -> SelectedHistoryStream:
        identity = (binding.kind, binding.fact_type, _where_projection(binding.where))
        predecessor = None
        if binding.kind == "state":
            cursor = connection.execute(
                """SELECT f.run_id, f.cycle_id, f.ordinal, f.kind, f.fact_bytes, m.completed_at
                   FROM cycle_facts_v1 AS f JOIN cycle_commit_markers_v1 AS m
                     ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
                   WHERE f.kind = ?
                     AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
                     AND json_extract(f.fact_bytes, '$.fact.where') = ?
                     AND json_extract(f.fact_bytes, '$.fact.when') <= ?
                   ORDER BY json_extract(f.fact_bytes, '$.fact.when') DESC,
                            f.cycle_id DESC, f.ordinal DESC, f.run_id DESC LIMIT 1""",
                (*identity, self.request.start),
            )
            try:
                row = cursor.fetchone()
            finally:
                cursor.close()
            if row is not None:
                predecessor = self._decoded(row, binding)
        start_operator = ">" if binding.kind == "state" or not self.request.include_start else ">="
        end_operator = "<=" if self.request.include_end else "<"
        cursor = connection.execute(
            f"""SELECT f.run_id, f.cycle_id, f.ordinal, f.kind, f.fact_bytes, m.completed_at
                FROM cycle_facts_v1 AS f JOIN cycle_commit_markers_v1 AS m
                  ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
                WHERE f.kind = ?
                  AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
                  AND json_extract(f.fact_bytes, '$.fact.where') = ?
                  AND json_extract(f.fact_bytes, '$.fact.when') {start_operator} ?
                  AND json_extract(f.fact_bytes, '$.fact.when') {end_operator} ?
                ORDER BY json_extract(f.fact_bytes, '$.fact.when'),
                         f.cycle_id, f.ordinal, f.run_id""",
            (*identity, self.request.start, self.request.end),
        )
        try:
            records = tuple(self._decoded(row, binding) for row in cursor)
        finally:
            cursor.close()
        return SelectedHistoryStream(binding, predecessor, records)

    def _decoded(self, row: tuple[object, ...], binding: LossStreamBinding) -> SelectedFact:
        run_id, cycle_id, ordinal, kind, encoded, completed_at = row
        if (
            type(run_id) is not str
            or not run_id
            or type(cycle_id) is not int
            or type(ordinal) is not int
            or type(encoded) is not bytes
        ):
            raise ValueError("Durable history row has invalid identity or bytes")
        if kind != binding.kind:
            raise ValueError("Durable history row has a different stream kind")
        decoded = decode_queued_fact(encoded, value_decoder=self.value_decoder)
        if (
            decoded.order != AppendOrder(cycle_id, ordinal)
            or decoded.fact.fact_type != binding.fact_type
            or decoded.fact.where != binding.where
            or decoded.fact.when > validate_instant(completed_at)
        ):
            raise ValueError("Durable history row differs from its index or cycle marker")
        return SelectedFact(decoded.fact, decoded.order, run_id)
