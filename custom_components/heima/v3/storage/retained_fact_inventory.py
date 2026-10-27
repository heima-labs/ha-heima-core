"""Validated committed fact rows for background retention maintenance."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.house_facts import HouseFact
from ..contracts.instants import EvidenceInstant, validate_instant
from ..contracts.location import location_key_json
from ..runtime.state_acceptance import AppendOrder
from .queued_fact_codec import FactValueDecoder, decode_queued_fact


@dataclass(frozen=True, slots=True)
class RetainedFactRow:
    run_id: str
    order: AppendOrder
    kind: str
    fact: HouseFact
    stream_ref: str

    @property
    def position(self) -> tuple[str, int, int]:
        return (self.run_id, self.order.cycle_id, self.order.ordinal)

    @property
    def chronology(self) -> tuple[EvidenceInstant, int, int, str]:
        return (self.fact.when, self.order.cycle_id, self.order.ordinal, self.run_id)


def read_retained_facts(
    connection: Connection,
    fact_type: str | None,
    value_decoder: FactValueDecoder,
) -> tuple[RetainedFactRow, ...]:
    """Read one type or all types, rejecting unmarked/unbound/corrupt rows."""
    if not connection.in_transaction:
        raise RuntimeError("Retention inventory requires an explicit transaction")
    if not callable(value_decoder):
        raise TypeError("Retention inventory requires a staged value decoder")
    query = """SELECT f.run_id, f.cycle_id, f.ordinal, f.kind, f.fact_bytes, m.completed_at
               FROM cycle_facts_v1 AS f
               LEFT JOIN cycle_commit_markers_v1 AS m
                 ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id"""
    if fact_type is not None:
        query += " WHERE json_extract(f.fact_bytes, '$.fact.fact_type') = ?"
    cursor = connection.execute(query, () if fact_type is None else (fact_type,))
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
            raise ValueError("Retention inventory found an unmarked or malformed fact")
        decoded = decode_queued_fact(encoded, value_decoder=value_decoder)
        if (
            decoded.order != AppendOrder(cycle_id, ordinal)
            or (fact_type is not None and decoded.fact.fact_type != fact_type)
            or decoded.fact.when > validate_instant(completed_at)
        ):
            raise ValueError("Retention inventory found a conflicting fact or cycle marker")
        cursor = connection.execute(
            """SELECT stream_ref, kind FROM loss_stream_bindings_v1
               WHERE fact_type = ? AND where_key = ?""",
            (decoded.fact.fact_type, location_key_json(decoded.fact.where)),
        )
        try:
            binding = cursor.fetchone()
        finally:
            cursor.close()
        if binding is None or binding[1] != kind or type(binding[0]) is not str:
            raise ValueError("Retention inventory found an unbound or mismatched fact kind")
        rows.append(RetainedFactRow(run_id, decoded.order, kind, decoded.fact, binding[0]))
    return tuple(rows)
