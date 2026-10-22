"""Atomic replacement of bounded critical-entity checkpoint projections."""

import json
from dataclasses import dataclass
from sqlite3 import Connection
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import (
    MAX_PAYLOAD_BYTES,
    PayloadValidationError,
    PreparedPayload,
    freeze_persisted_projection,
)


def prepare_recovery_checkpoint_schema(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Recovery checkpoint schema requires a transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_checkpoint_v1 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            completed_at TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_checkpoint_entities_v1 (
            entity_id TEXT PRIMARY KEY NOT NULL CHECK(entity_id <> ''),
            envelope_bytes BLOB NOT NULL
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True, init=False)
class CriticalEntityCheckpoint:
    """Detached typed envelope; producer already selected/redacted attributes."""

    entity_id: str
    envelope_bytes: bytes

    def __init__(self) -> None:
        raise TypeError("Prepare a critical-entity checkpoint projection")


def prepare_critical_entity_checkpoint(
    entity_id: str, normalized_projection: dict[str, object]
) -> CriticalEntityCheckpoint:
    if type(entity_id) is not str or not entity_id:
        raise ValueError("Critical checkpoint entity id must be nonempty text")
    projection = freeze_persisted_projection(normalized_projection)
    encoded = canonical_json_bytes({"entity_id": entity_id, "projection": projection.value})
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise ValueError("Critical checkpoint envelope exceeds 8 KiB")
    entry = object.__new__(CriticalEntityCheckpoint)
    object.__setattr__(entry, "entity_id", entity_id)
    object.__setattr__(entry, "envelope_bytes", encoded)
    return entry


@dataclass(frozen=True, slots=True)
class PreparedCriticalCheckpointEntries:
    entries: tuple[CriticalEntityCheckpoint, ...]
    omitted_entity_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.entries) is not tuple or type(self.omitted_entity_ids) is not tuple:
            raise TypeError("Checkpoint preparation requires immutable tuples")
        if any(type(entry) is not CriticalEntityCheckpoint for entry in self.entries):
            raise TypeError("Checkpoint preparation requires critical-entity entries")
        ids = tuple(entry.entity_id for entry in self.entries) + self.omitted_entity_ids
        if any(type(entity_id) is not str or not entity_id for entity_id in ids):
            raise ValueError("Checkpoint preparation requires nonempty entity ids")
        if len(ids) != len(set(ids)):
            raise ValueError("Checkpoint preparation has duplicate entity ids")
        entry_ids = tuple(entry.entity_id for entry in self.entries)
        if entry_ids != tuple(sorted(entry_ids)):
            raise ValueError("Checkpoint entries must be in canonical entity order")


def prepare_critical_checkpoint_entries(
    allowed_entity_ids: tuple[str, ...],
    normalized_projections: dict[str, dict[str, object]],
) -> PreparedCriticalCheckpointEntries:
    """An invalid entry loses its old baseline, without discarding valid peers."""
    if type(allowed_entity_ids) is not tuple or len(set(allowed_entity_ids)) != len(
        allowed_entity_ids
    ):
        raise ValueError("Critical checkpoint allowlist must be distinct")
    if any(type(entity_id) is not str or not entity_id for entity_id in allowed_entity_ids):
        raise ValueError("Critical checkpoint allowlist needs nonempty entity ids")
    if type(normalized_projections) is not dict:
        raise TypeError("Critical checkpoint projections require a mapping")
    if set(normalized_projections) - set(allowed_entity_ids):
        raise ValueError("Checkpoint projection outside critical allowlist")
    entries = []
    omitted = []
    for entity_id in sorted(allowed_entity_ids):
        projection = normalized_projections.get(entity_id)
        if projection is None:
            omitted.append(entity_id)
            continue
        try:
            entries.append(prepare_critical_entity_checkpoint(entity_id, projection))
        except PayloadValidationError, ValueError:
            omitted.append(entity_id)
    return PreparedCriticalCheckpointEntries(tuple(entries), tuple(omitted))


@dataclass(frozen=True, slots=True)
class ReplaceCriticalCheckpointEntries:
    completed_at: EvidenceInstant
    prepared: PreparedCriticalCheckpointEntries

    def __post_init__(self) -> None:
        parse_instant(self.completed_at)
        if type(self.prepared) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Checkpoint replacement requires prepared entries")
        PreparedCriticalCheckpointEntries.__post_init__(self.prepared)

    def __call__(self, connection: Connection) -> None:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Recovery checkpoint replacement requires a transaction")
        old_meta = connection.execute(
            "SELECT completed_at FROM recovery_checkpoint_v1 WHERE slot = 1"
        ).fetchone()
        if old_meta is not None:
            parse_instant(old_meta[0])
            if self.completed_at < old_meta[0]:
                raise ValueError("Checkpoint replacement cannot move backward")
            if self.completed_at == old_meta[0]:
                old_entries = tuple(
                    connection.execute(
                        "SELECT entity_id, envelope_bytes FROM recovery_checkpoint_entities_v1 ORDER BY entity_id"
                    ).fetchall()
                )
                expected = tuple(
                    (entry.entity_id, entry.envelope_bytes) for entry in self.prepared.entries
                )
                if old_entries != expected:
                    raise ValueError("Checkpoint instant already has different content")
                return
        connection.execute("DELETE FROM recovery_checkpoint_entities_v1").close()
        for entry in self.prepared.entries:
            connection.execute(
                "INSERT INTO recovery_checkpoint_entities_v1 VALUES (?, ?)",
                (entry.entity_id, entry.envelope_bytes),
            ).close()
        connection.execute(
            """INSERT INTO recovery_checkpoint_v1 VALUES (1, ?)
               ON CONFLICT(slot) DO UPDATE SET completed_at = excluded.completed_at""",
            (self.completed_at,),
        ).close()


@dataclass(frozen=True, slots=True)
class StoredCriticalCheckpointEntries:
    completed_at: EvidenceInstant
    entities: tuple[tuple[str, PreparedPayload], ...]


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Checkpoint envelope has a duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ValueError(f"Checkpoint envelope has a non-JSON number: {value}")


def read_critical_checkpoint_entries(
    connection: Connection,
) -> StoredCriticalCheckpointEntries | None:
    """Decode a committed snapshot; any corrupt entry denies the baseline."""
    if not connection.in_transaction:
        raise RuntimeError("Recovery checkpoint read requires a transaction")
    meta = connection.execute(
        "SELECT completed_at FROM recovery_checkpoint_v1 WHERE slot = 1"
    ).fetchone()
    rows = connection.execute(
        "SELECT entity_id, envelope_bytes FROM recovery_checkpoint_entities_v1 ORDER BY entity_id"
    ).fetchall()
    if meta is None:
        if rows:
            raise ValueError("Checkpoint entries exist without a committed snapshot")
        return None
    parse_instant(meta[0])
    entities = []
    for entity_id, encoded in rows:
        if type(encoded) is not bytes or len(encoded) > MAX_PAYLOAD_BYTES:
            raise ValueError("Checkpoint envelope is not bounded bytes")
        try:
            data = json.loads(
                encoded.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
        except (UnicodeError, json.JSONDecodeError) as error:
            raise ValueError("Checkpoint envelope is not UTF-8 JSON") from error
        if type(data) is not dict or data.keys() != {"entity_id", "projection"}:
            raise ValueError("Checkpoint envelope has an invalid field set")
        if data["entity_id"] != entity_id:
            raise ValueError("Checkpoint envelope identity differs from its key")
        raw_projection = data["projection"]
        if type(raw_projection) is not dict:
            raise ValueError("Checkpoint projection must be an object")
        projection = cast(dict[str, object], raw_projection)
        prepared = prepare_critical_entity_checkpoint(entity_id, projection)
        if prepared.envelope_bytes != encoded:
            raise ValueError("Checkpoint envelope is not canonical JSON")
        entities.append((entity_id, freeze_persisted_projection(projection)))
    return StoredCriticalCheckpointEntries(meta[0], tuple(entities))
