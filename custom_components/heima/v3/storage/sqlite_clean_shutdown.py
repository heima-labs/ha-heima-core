"""Single-use clean-cycle marker, separate from historical observation stops."""

from __future__ import annotations

import json
from dataclasses import dataclass
from sqlite3 import Connection
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import FactIdentityKey, fact_identity_key
from ..contracts.house_facts import house_fact_canonical_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import freeze_persisted_projection
from ..runtime.previous_cycle import PreviousCycleSnapshot
from .queued_fact_codec import FactValueDecoder, decode_queued_fact


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Clean shutdown SQL requires an explicit transaction")


def prepare_clean_shutdown_schema(connection: Connection) -> None:
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS clean_shutdown_markers_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            run_id TEXT NOT NULL CHECK(run_id <> ''),
            cycle_id INTEGER NOT NULL CHECK(cycle_id >= 1),
            completed_at TEXT NOT NULL,
            generation_id TEXT NOT NULL CHECK(generation_id <> '')
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS clean_cycle_snapshot_v1 (
            fact_type TEXT NOT NULL,
            where_json TEXT NOT NULL,
            fact_bytes BLOB,
            PRIMARY KEY(fact_type, where_json)
        ) STRICT"""
    ).close()


def _where_json(key: FactIdentityKey) -> str:
    where = key.where
    return canonical_json_bytes(
        {
            "scope": where.scope,
            "room_id": where.room_id,
            "zone_id": where.zone_id,
            "room_ids": None if where.room_ids is None else sorted(where.room_ids),
        }
    ).decode("utf-8")


@dataclass(frozen=True, slots=True)
class CleanSnapshotRow:
    fact_type: str
    where_json: str
    fact_bytes: bytes | None


@dataclass(frozen=True, slots=True)
class ConsumedCleanCycle:
    marker: CleanCycleMarker
    rows: tuple[CleanSnapshotRow, ...]


@dataclass(frozen=True, slots=True)
class CleanCycleMarker:
    run_id: str
    cycle_id: int
    completed_at: EvidenceInstant
    generation_id: str

    def __post_init__(self) -> None:
        if type(self.run_id) is not str or not self.run_id:
            raise ValueError("Clean marker requires a run ID")
        if type(self.cycle_id) is not int or self.cycle_id < 1:
            raise ValueError("Clean marker requires a completed cycle ID")
        parse_instant(self.completed_at)
        if type(self.generation_id) is not str or not self.generation_id:
            raise ValueError("Clean marker requires a generation ID")
        freeze_persisted_projection(
            {
                "run_id": self.run_id,
                "cycle_id": self.cycle_id,
                "completed_at": self.completed_at,
                "generation_id": self.generation_id,
            }
        )


@dataclass(frozen=True, slots=True)
class CleanMarkerWriteResult:
    marker: CleanCycleMarker
    recorded: bool


@dataclass(frozen=True, slots=True)
class RecordCleanCycleMarker:
    """Final write after a proved stop and last successful durable cycle.

    The lifecycle owner must pass only its last matched committed batch and
    active generation. SQL independently checks the stop and last cycle row.
    """

    marker: CleanCycleMarker
    stopped_at: EvidenceInstant
    snapshot: PreviousCycleSnapshot | None = None

    def __post_init__(self) -> None:
        if type(self.marker) is not CleanCycleMarker:
            raise TypeError("Clean marker write requires a concrete marker")
        CleanCycleMarker.__post_init__(self.marker)
        parse_instant(self.stopped_at)
        if self.marker.completed_at > self.stopped_at:
            raise ValueError("Clean cycle completed after observation stop")
        if self.snapshot is not None:
            if type(self.snapshot) is not PreviousCycleSnapshot:
                raise TypeError("Clean marker requires a frozen previous-cycle snapshot")
            if not self.snapshot.records.keys() <= self.snapshot.declared:
                raise ValueError("Clean snapshot contains an undeclared key")

    def __call__(self, connection: Connection) -> CleanMarkerWriteResult:
        self.__post_init__()
        _transaction(connection)
        marker = self.marker
        stop = connection.execute(
            "SELECT run_id, stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1"
        ).fetchone()
        if stop != (marker.run_id, self.stopped_at):
            raise ValueError("Clean marker requires its durable orderly stop")
        latest = connection.execute(
            """SELECT cycle_id, completed_at, rowid FROM cycle_commit_markers_v1
               WHERE run_id = ? ORDER BY cycle_id DESC LIMIT 1""",
            (marker.run_id,),
        ).fetchone()
        if latest is None or latest[:2] != (marker.cycle_id, marker.completed_at):
            raise ValueError("Clean marker requires the last durable cycle")
        snapshot_rows = self._snapshot_rows(connection, latest[2])
        stored_snapshot = tuple(
            connection.execute(
                "SELECT fact_type, where_json, fact_bytes FROM clean_cycle_snapshot_v1 ORDER BY fact_type, where_json"
            )
        )
        stored = connection.execute(
            """SELECT run_id, cycle_id, completed_at, generation_id
               FROM clean_shutdown_markers_v1 WHERE slot = 1"""
        ).fetchone()
        identity = (
            marker.run_id,
            marker.cycle_id,
            marker.completed_at,
            marker.generation_id,
        )
        if stored is not None:
            if stored != identity or stored_snapshot != snapshot_rows:
                raise ValueError("Clean marker conflicts with an existing final cycle")
            return CleanMarkerWriteResult(marker, False)
        if stored_snapshot:
            raise ValueError("Clean snapshot exists without its marker")
        connection.execute(
            "INSERT INTO clean_shutdown_markers_v1 VALUES (1, ?, ?, ?, ?)", identity
        ).close()
        connection.executemany(
            "INSERT INTO clean_cycle_snapshot_v1 VALUES (?, ?, ?)", snapshot_rows
        ).close()
        return CleanMarkerWriteResult(marker, True)

    def _snapshot_rows(
        self, connection: Connection, marker_rowid: int
    ) -> tuple[tuple[str, str, bytes | None], ...]:
        snapshot = self.snapshot
        if snapshot is None:
            return ()
        rows: list[tuple[str, str, bytes | None]] = []
        for key in sorted(snapshot.declared, key=lambda item: (item.fact_type, _where_json(item))):
            if type(key) is not FactIdentityKey:
                raise TypeError("Clean snapshot declaration must be a state identity key")
            where_json = _where_json(key)
            fact = snapshot.records.get(key)
            encoded = None
            if fact is not None:
                if fact_identity_key(fact) != key or fact.when > self.marker.completed_at:
                    raise ValueError("Clean snapshot fact differs from its final cycle")
                row = connection.execute(
                    """SELECT f.fact_bytes FROM cycle_facts_v1 AS f
                       JOIN cycle_commit_markers_v1 AS m
                         ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
                       WHERE f.kind = 'state' AND m.rowid <= ?
                         AND json_extract(f.fact_bytes, '$.fact.fact_type') = ?
                         AND json_extract(f.fact_bytes, '$.fact.where') = ?
                       ORDER BY m.rowid DESC, f.ordinal DESC LIMIT 1""",
                    (marker_rowid, key.fact_type, where_json),
                ).fetchone()
                if row is None or type(row[0]) is not bytes:
                    raise ValueError("Clean snapshot fact has no durable state record")
                decoded = json.loads(row[0])
                if (
                    type(decoded) is not dict
                    or "fact" not in decoded
                    or canonical_json_bytes(decoded["fact"]) != house_fact_canonical_bytes(fact)
                ):
                    raise ValueError("Clean snapshot differs from latest durable state")
                encoded = row[0]
            rows.append((key.fact_type, where_json, encoded))
        return tuple(rows)


def consume_clean_cycle_marker(connection: Connection) -> ConsumedCleanCycle | None:
    """Remove the marker in the startup-opening transaction before exposure.

    A malformed or mismatched marker is spent and provides no hydration token.
    The separate orderly observation stop still decides the process gap start.
    """
    _transaction(connection)
    row = connection.execute(
        """SELECT run_id, cycle_id, completed_at, generation_id
           FROM clean_shutdown_markers_v1 WHERE slot = 1"""
    ).fetchone()
    if row is None:
        return None
    raw_rows = tuple(
        connection.execute(
            "SELECT fact_type, where_json, fact_bytes FROM clean_cycle_snapshot_v1 ORDER BY fact_type, where_json"
        )
    )
    connection.execute("DELETE FROM clean_shutdown_markers_v1 WHERE slot = 1").close()
    connection.execute("DELETE FROM clean_cycle_snapshot_v1").close()
    try:
        marker = CleanCycleMarker(*row)
    except TypeError, ValueError:
        return None
    stop = connection.execute(
        "SELECT run_id, stopped_at FROM orderly_observation_stops_v1 WHERE slot = 1"
    ).fetchone()
    if stop is None or stop[0] != marker.run_id:
        return None
    try:
        parse_instant(stop[1])
    except TypeError, ValueError:
        return None
    if stop[1] < marker.completed_at:
        return None
    latest = connection.execute(
        """SELECT cycle_id, completed_at FROM cycle_commit_markers_v1
           WHERE run_id = ? ORDER BY cycle_id DESC LIMIT 1""",
        (marker.run_id,),
    ).fetchone()
    if latest != (marker.cycle_id, marker.completed_at):
        return None
    if any(
        type(fact_type) is not str
        or type(where_json) is not str
        or (fact_bytes is not None and type(fact_bytes) is not bytes)
        for fact_type, where_json, fact_bytes in raw_rows
    ):
        return None
    return ConsumedCleanCycle(marker, tuple(CleanSnapshotRow(*row) for row in raw_rows))


def restore_clean_cycle_snapshot(
    consumed: ConsumedCleanCycle,
    *,
    active_generation_id: str,
    declared: frozenset[FactIdentityKey],
    value_decoder: FactValueDecoder,
) -> PreviousCycleSnapshot | None:
    """Decode only a matched, complete declaration from a consumed token.

    The HA composition owner must supply its validated active generation and
    staged value decoder. A changed generation or malformed snapshot yields no
    predecessor. This is a bounded in-memory read after startup COMMIT.
    """
    if type(consumed) is not ConsumedCleanCycle:
        raise TypeError("Clean restoration requires its consumed token")
    if type(active_generation_id) is not str or not active_generation_id:
        raise ValueError("Clean restoration requires an active generation ID")
    if type(declared) is not frozenset or any(type(key) is not FactIdentityKey for key in declared):
        raise TypeError("Clean restoration requires declared state keys")
    if not callable(value_decoder):
        raise TypeError("Clean restoration requires a staged value decoder")
    if active_generation_id != consumed.marker.generation_id:
        return None
    expected = {(key.fact_type, _where_json(key)): key for key in declared}
    rows = consumed.rows
    if len(rows) != len(expected):
        return None
    records = {}
    seen: set[tuple[str, str]] = set()
    for row in rows:
        identity = (row.fact_type, row.where_json)
        key = expected.get(identity)
        if key is None or identity in seen:
            return None
        seen.add(identity)
        if row.fact_bytes is None:
            continue
        try:
            decoded = decode_queued_fact(row.fact_bytes, value_decoder=value_decoder)
        except TypeError, ValueError, json.JSONDecodeError:
            return None
        if (
            fact_identity_key(decoded.fact) != key
            or decoded.fact.when > consumed.marker.completed_at
        ):
            return None
        records[key] = decoded.fact
    return PreviousCycleSnapshot(declared, MappingProxyType(records))
