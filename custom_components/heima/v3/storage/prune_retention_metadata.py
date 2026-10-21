"""Discard early-pruning markers after ordinary retention subsumes them."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant, parse_instant
from .queued_fact_codec import FactValueDecoder
from .retained_fact_inventory import read_retained_facts


@dataclass(frozen=True, slots=True)
class PruneObsoleteEarlyMarkers:
    """Run in background after ordinary time pruning, in the writer transaction.

    The applied cutoff, not today's target floor, proves that old evictable
    records were actually removed. A state marker also needs a later retained
    latest value, since that value can outlive ordinary time retention.
    """

    value_decoder: FactValueDecoder

    def __post_init__(self) -> None:
        if not callable(self.value_decoder):
            raise TypeError("Marker pruning requires a staged value decoder")

    def __call__(self, connection: Connection) -> int:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Marker pruning requires an explicit transaction")
        facts = read_retained_facts(connection, None, self.value_decoder)
        latest_state: dict[str, tuple[EvidenceInstant, int, int, str]] = {}
        for row in facts:
            if row.kind == "state":
                previous = latest_state.get(row.stream_ref)
                if previous is None or row.chronology > previous:
                    latest_state[row.stream_ref] = row.chronology
        cursor = connection.execute(
            """SELECT p.stream_ref, p.last_early_pruning_at,
                      b.kind, b.fact_type, t.last_cutoff
               FROM stream_early_pruning_v1 AS p
               LEFT JOIN loss_stream_bindings_v1 AS b ON b.stream_ref = p.stream_ref
               LEFT JOIN fact_type_time_pruning_v1 AS t ON t.fact_type = b.fact_type"""
        )
        try:
            markers = tuple(cursor)
        finally:
            cursor.close()
        victims = []
        for stream_ref, marker, kind, fact_type, cutoff in markers:
            if type(stream_ref) is not str or not stream_ref:
                raise ValueError("Early-pruning marker has invalid stream identity")
            parse_instant(marker)
            if kind not in ("state", "event") or type(fact_type) is not str:
                raise ValueError("Early-pruning marker has no durable stream binding")
            if cutoff is None:
                continue
            parse_instant(cutoff)
            if cutoff <= marker:
                continue
            if kind == "state":
                latest = latest_state.get(stream_ref)
                if latest is None or latest[0] <= marker:
                    continue
            victims.append((stream_ref,))
        if victims:
            connection.executemany(
                "DELETE FROM stream_early_pruning_v1 WHERE stream_ref = ?", victims
            ).close()
        return len(victims)
