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
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet


def prepare_recovery_checkpoint_schema(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Recovery checkpoint schema requires a transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_checkpoint_v2 (
            slot INTEGER PRIMARY KEY CHECK(slot = 1),
            completed_at TEXT NOT NULL,
            generation_id TEXT NOT NULL,
            observation_set_fingerprint TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_checkpoint_entities_v2 (
            member_kind TEXT NOT NULL CHECK(member_kind IN ('sensor', 'actuator_channel', 'power_evidence')),
            member_key TEXT NOT NULL CHECK(member_key <> ''),
            envelope_bytes BLOB NOT NULL,
            PRIMARY KEY(member_kind, member_key)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True, init=False)
class CriticalEntityCheckpoint:
    """Detached typed envelope; producer already selected/redacted attributes."""

    member: RecoveryObservationMember
    envelope_bytes: bytes

    def __init__(self) -> None:
        raise TypeError("Prepare a critical-entity checkpoint projection")


def prepare_critical_entity_checkpoint(
    member: RecoveryObservationMember, normalized_projection: dict[str, object]
) -> CriticalEntityCheckpoint:
    if type(member) is not RecoveryObservationMember:
        raise TypeError("Checkpoint requires a recovery observation member")
    RecoveryObservationMember.__post_init__(member)
    projection = freeze_persisted_projection(normalized_projection)
    encoded = canonical_json_bytes({"member": member, "projection": projection.value})
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise ValueError("Critical checkpoint envelope exceeds 8 KiB")
    entry = object.__new__(CriticalEntityCheckpoint)
    object.__setattr__(entry, "member", member)
    object.__setattr__(entry, "envelope_bytes", encoded)
    return entry


@dataclass(frozen=True, slots=True)
class PreparedCriticalCheckpointEntries:
    observation_set: RecoveryObservationSet
    entries: tuple[CriticalEntityCheckpoint, ...]
    omitted_members: tuple[RecoveryObservationMember, ...]

    def __post_init__(self) -> None:
        if type(self.observation_set) is not RecoveryObservationSet:
            raise TypeError("Checkpoint needs a staged recovery observation set")
        RecoveryObservationSet.__post_init__(self.observation_set)
        if type(self.entries) is not tuple or type(self.omitted_members) is not tuple:
            raise TypeError("Checkpoint preparation requires immutable tuples")
        if any(type(entry) is not CriticalEntityCheckpoint for entry in self.entries):
            raise TypeError("Checkpoint preparation requires critical-entity entries")
        members = tuple(entry.member for entry in self.entries) + self.omitted_members
        if any(type(member) is not RecoveryObservationMember for member in members):
            raise TypeError("Checkpoint preparation requires observation members")
        if set(members) != set(self.observation_set.members) or len(members) != len(
            self.observation_set.members
        ):
            raise ValueError("Checkpoint entries must exactly cover the observation set")
        entry_members = tuple(entry.member for entry in self.entries)
        if entry_members != tuple(
            sorted(entry_members, key=lambda item: (item.kind, item.member_key))
        ):
            raise ValueError("Checkpoint entries must be in canonical member order")


def prepare_critical_checkpoint_entries(
    observation_set: RecoveryObservationSet,
    normalized_projections: dict[RecoveryObservationMember, dict[str, object]],
) -> PreparedCriticalCheckpointEntries:
    """An invalid entry loses its old baseline, without discarding valid peers."""
    if type(observation_set) is not RecoveryObservationSet:
        raise TypeError("Checkpoint requires a recovery observation set")
    RecoveryObservationSet.__post_init__(observation_set)
    if type(normalized_projections) is not dict:
        raise TypeError("Critical checkpoint projections require a mapping")
    if set(normalized_projections) - set(observation_set.members):
        raise ValueError("Checkpoint projection outside recovery observation set")
    entries = []
    omitted = []
    for member in observation_set.members:
        projection = normalized_projections.get(member)
        if projection is None:
            omitted.append(member)
            continue
        try:
            entries.append(prepare_critical_entity_checkpoint(member, projection))
        except PayloadValidationError, ValueError:
            omitted.append(member)
    return PreparedCriticalCheckpointEntries(observation_set, tuple(entries), tuple(omitted))


@dataclass(frozen=True, slots=True)
class ReplaceCriticalCheckpointEntries:
    completed_at: EvidenceInstant
    prepared: PreparedCriticalCheckpointEntries

    def __post_init__(self) -> None:
        parse_instant(self.completed_at)
        if type(self.prepared) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Checkpoint replacement requires prepared entries")
        PreparedCriticalCheckpointEntries.__post_init__(self.prepared)

    def __call__(self, connection: Connection) -> bool:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Recovery checkpoint replacement requires a transaction")
        old_meta = connection.execute(
            "SELECT completed_at, generation_id, observation_set_fingerprint FROM recovery_checkpoint_v2 WHERE slot = 1"
        ).fetchone()
        if old_meta is not None:
            parse_instant(old_meta[0])
            if self.completed_at < old_meta[0]:
                raise ValueError("Checkpoint replacement cannot move backward")
            if self.completed_at == old_meta[0]:
                old_entries = tuple(
                    connection.execute(
                        "SELECT member_kind, member_key, envelope_bytes FROM recovery_checkpoint_entities_v2 ORDER BY member_kind, member_key"
                    ).fetchall()
                )
                expected = tuple(
                    (entry.member.kind, entry.member.member_key, entry.envelope_bytes)
                    for entry in self.prepared.entries
                )
                member_set = self.prepared.observation_set
                if old_entries != expected or old_meta[1:] != (
                    member_set.generation_id,
                    member_set.fingerprint,
                ):
                    raise ValueError("Checkpoint instant already has different content")
                return False
        connection.execute("DELETE FROM recovery_checkpoint_entities_v2").close()
        for entry in self.prepared.entries:
            connection.execute(
                "INSERT INTO recovery_checkpoint_entities_v2 VALUES (?, ?, ?)",
                (entry.member.kind, entry.member.member_key, entry.envelope_bytes),
            ).close()
        connection.execute(
            """INSERT INTO recovery_checkpoint_v2 VALUES (1, ?, ?, ?)
               ON CONFLICT(slot) DO UPDATE SET completed_at = excluded.completed_at,
               generation_id = excluded.generation_id,
               observation_set_fingerprint = excluded.observation_set_fingerprint""",
            (
                self.completed_at,
                self.prepared.observation_set.generation_id,
                self.prepared.observation_set.fingerprint,
            ),
        ).close()
        return True


@dataclass(frozen=True, slots=True)
class StoredCriticalCheckpointEntries:
    completed_at: EvidenceInstant
    generation_id: str
    observation_set_fingerprint: str
    entities: tuple[tuple[RecoveryObservationMember, PreparedPayload], ...]

    def for_observation_set(
        self, observation_set: RecoveryObservationSet
    ) -> tuple[tuple[RecoveryObservationMember, PreparedPayload], ...] | None:
        """A previous generation or changed membership cannot supply a baseline."""
        RecoveryObservationSet.__post_init__(observation_set)
        if (
            self.generation_id != observation_set.generation_id
            or self.observation_set_fingerprint != observation_set.fingerprint
            or any(member not in observation_set.members for member, _ in self.entities)
        ):
            return None
        return self.entities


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
        "SELECT completed_at, generation_id, observation_set_fingerprint FROM recovery_checkpoint_v2 WHERE slot = 1"
    ).fetchone()
    rows = connection.execute(
        "SELECT member_kind, member_key, envelope_bytes FROM recovery_checkpoint_entities_v2 ORDER BY member_kind, member_key"
    ).fetchall()
    if meta is None:
        if rows:
            raise ValueError("Checkpoint entries exist without a committed snapshot")
        return None
    parse_instant(meta[0])
    entities = []
    if type(meta[1]) is not str or not meta[1] or type(meta[2]) is not str or not meta[2]:
        raise ValueError("Checkpoint observation set identity is invalid")
    for member_kind, member_key, encoded in rows:
        member = RecoveryObservationMember(member_key, member_kind)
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
        if type(data) is not dict or data.keys() != {"member", "projection"}:
            raise ValueError("Checkpoint envelope has an invalid field set")
        if data["member"] != {"member_key": member_key, "kind": member_kind}:
            raise ValueError("Checkpoint envelope identity differs from its key")
        raw_projection = data["projection"]
        if type(raw_projection) is not dict:
            raise ValueError("Checkpoint projection must be an object")
        projection = cast(dict[str, object], raw_projection)
        prepared = prepare_critical_entity_checkpoint(member, projection)
        if prepared.envelope_bytes != encoded:
            raise ValueError("Checkpoint envelope is not canonical JSON")
        entities.append((member, freeze_persisted_projection(projection)))
    return StoredCriticalCheckpointEntries(meta[0], meta[1], meta[2], tuple(entities))
