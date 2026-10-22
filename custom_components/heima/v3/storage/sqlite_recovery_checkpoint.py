"""Atomic replacement of bounded critical-entity checkpoint projections."""

import json
from dataclasses import dataclass
from sqlite3 import Connection
from typing import Literal, cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import (
    MAX_PAYLOAD_BYTES,
    PayloadValidationError,
    PreparedPayload,
    freeze_persisted_projection,
)
from ..contracts.recovery_observations import RecoveryObservationMember, RecoveryObservationSet
from ..contracts.recovery_view import RecoveryFacetBaseline, RecoveryTargetSnapshot
from .sqlite_recovery_confirmation import prepare_recovery_confirmation_schema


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
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_checkpoint_targets_v1 (
            actuator_id TEXT NOT NULL CHECK(actuator_id <> ''),
            controlled_channel TEXT NOT NULL CHECK(controlled_channel <> ''),
            envelope_bytes BLOB NOT NULL,
            PRIMARY KEY(actuator_id, controlled_channel)
        ) STRICT"""
    ).close()
    prepare_recovery_confirmation_schema(connection)


@dataclass(frozen=True, slots=True, init=False)
class PreparedRecoveryTarget:
    snapshot: RecoveryTargetSnapshot
    envelope_bytes: bytes

    def __init__(self) -> None:
        raise TypeError("Prepare a recovery target checkpoint envelope")


def prepare_recovery_target_checkpoint(snapshot: RecoveryTargetSnapshot) -> PreparedRecoveryTarget:
    if type(snapshot) is not RecoveryTargetSnapshot:
        raise TypeError("Recovery checkpoint requires a typed target")
    snapshot.__post_init__()
    encoded = canonical_json_bytes({"snapshot": snapshot})
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise ValueError("Recovery target checkpoint envelope exceeds 8 KiB")
    prepared = object.__new__(PreparedRecoveryTarget)
    object.__setattr__(prepared, "snapshot", snapshot)
    object.__setattr__(prepared, "envelope_bytes", encoded)
    return prepared


@dataclass(frozen=True, slots=True)
class PreparedRecoveryTargets:
    entries: tuple[PreparedRecoveryTarget, ...]

    def __post_init__(self) -> None:
        if type(self.entries) is not tuple:
            raise TypeError("Recovery targets require an immutable tuple")
        if any(type(entry) is not PreparedRecoveryTarget for entry in self.entries):
            raise TypeError("Recovery targets require prepared entries")
        keys = tuple(
            (entry.snapshot.actuator_id, entry.snapshot.controlled_channel)
            for entry in self.entries
        )
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Recovery targets require canonical unique channel order")
        for entry in self.entries:
            if (
                prepare_recovery_target_checkpoint(entry.snapshot).envelope_bytes
                != entry.envelope_bytes
            ):
                raise ValueError("Prepared recovery target content changed")


def prepare_recovery_targets(
    snapshots: tuple[RecoveryTargetSnapshot, ...],
) -> PreparedRecoveryTargets:
    if type(snapshots) is not tuple:
        raise TypeError("Recovery targets require a tuple")
    return PreparedRecoveryTargets(
        tuple(prepare_recovery_target_checkpoint(snapshot) for snapshot in snapshots)
    )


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
    targets: PreparedRecoveryTargets | None = None

    def __post_init__(self) -> None:
        parse_instant(self.completed_at)
        if type(self.prepared) is not PreparedCriticalCheckpointEntries:
            raise TypeError("Checkpoint replacement requires prepared entries")
        PreparedCriticalCheckpointEntries.__post_init__(self.prepared)
        if self.targets is not None:
            if type(self.targets) is not PreparedRecoveryTargets:
                raise TypeError("Checkpoint targets must be prepared")
            self.targets.__post_init__()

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
                if self.targets is not None:
                    old_targets = tuple(
                        connection.execute(
                            "SELECT actuator_id, controlled_channel, envelope_bytes FROM recovery_checkpoint_targets_v1 ORDER BY actuator_id, controlled_channel"
                        ).fetchall()
                    )
                    expected_targets = tuple(
                        (
                            entry.snapshot.actuator_id,
                            entry.snapshot.controlled_channel,
                            entry.envelope_bytes,
                        )
                        for entry in self.targets.entries
                    )
                    if old_targets != expected_targets:
                        raise ValueError("Checkpoint instant already has different content")
                return False
        connection.execute("DELETE FROM recovery_checkpoint_entities_v2").close()
        for entry in self.prepared.entries:
            connection.execute(
                "INSERT INTO recovery_checkpoint_entities_v2 VALUES (?, ?, ?)",
                (entry.member.kind, entry.member.member_key, entry.envelope_bytes),
            ).close()
        if self.targets is not None:
            connection.execute("DELETE FROM recovery_checkpoint_targets_v1").close()
            for target_entry in self.targets.entries:
                connection.execute(
                    "INSERT INTO recovery_checkpoint_targets_v1 VALUES (?, ?, ?)",
                    (
                        target_entry.snapshot.actuator_id,
                        target_entry.snapshot.controlled_channel,
                        target_entry.envelope_bytes,
                    ),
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


def _required_text(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Recovery target field must be text")
    return value


def _optional_text(value: object) -> str | None:
    return None if value is None else _required_text(value)


def _recovery_target_from_json(value: object) -> RecoveryTargetSnapshot:
    if type(value) is not dict:
        raise ValueError("Recovery target must be an object")
    data = cast(dict[str, object], value)
    if set(data) != {
        "actuator_id",
        "controlled_channel",
        "entity_id",
        "target_contract_id",
        "facets",
        "policy",
        "actuator_configuration_fingerprint",
    }:
        raise ValueError("Recovery target has an invalid field set")
    raw_facets = data["facets"]
    if type(raw_facets) is not list:
        raise ValueError("Recovery target facets must be an array")
    facets: list[RecoveryFacetBaseline] = []
    for raw in cast(list[object], raw_facets):
        if type(raw) is not dict:
            raise ValueError("Recovery facet must be an object")
        facet = cast(dict[str, object], raw)
        if set(facet) != {
            "facet",
            "value",
            "captured_at",
            "authority_kind",
            "reaction_id",
            "configuration_generation_id",
            "direct_source_kind",
        }:
            raise ValueError("Recovery facet has an invalid field set")
        authority = _required_text(facet["authority_kind"])
        direct_source = _optional_text(facet["direct_source_kind"])
        if authority not in ("reaction", "direct") or direct_source not in (
            None,
            "admin_command",
            "user_response",
        ):
            raise ValueError("Recovery facet has an invalid authority")
        facets.append(
            RecoveryFacetBaseline(
                _required_text(facet["facet"]),
                _required_text(facet["value"]),
                EvidenceInstant(_required_text(facet["captured_at"])),
                cast(Literal["reaction", "direct"], authority),
                _optional_text(facet["reaction_id"]),
                _optional_text(facet["configuration_generation_id"]),
                cast(Literal["admin_command", "user_response"] | None, direct_source),
            )
        )
    policy = _required_text(data["policy"])
    if policy not in ("reconcile", "require_confirmation"):
        raise ValueError("Recovery target has an invalid policy")
    return RecoveryTargetSnapshot(
        _required_text(data["actuator_id"]),
        _required_text(data["controlled_channel"]),
        _required_text(data["entity_id"]),
        _required_text(data["target_contract_id"]),
        tuple(facets),
        cast(Literal["reconcile", "require_confirmation"], policy),
        _required_text(data["actuator_configuration_fingerprint"]),
    )


def read_recovery_target_snapshots(connection: Connection) -> tuple[RecoveryTargetSnapshot, ...]:
    """Strictly decode only targets from the last completed checkpoint."""
    if not connection.in_transaction:
        raise RuntimeError("Recovery target read requires a transaction")
    meta = connection.execute(
        "SELECT completed_at FROM recovery_checkpoint_v2 WHERE slot = 1"
    ).fetchone()
    rows = connection.execute(
        "SELECT actuator_id, controlled_channel, envelope_bytes FROM recovery_checkpoint_targets_v1 ORDER BY actuator_id, controlled_channel"
    ).fetchall()
    if meta is None:
        if rows:
            raise ValueError("Recovery targets exist without a completed checkpoint")
        return ()
    parse_instant(meta[0])
    result: list[RecoveryTargetSnapshot] = []
    for actuator_id, controlled_channel, encoded in rows:
        if type(encoded) is not bytes or len(encoded) > MAX_PAYLOAD_BYTES:
            raise ValueError("Recovery target envelope is not bounded bytes")
        try:
            data = json.loads(
                encoded.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
        except (UnicodeError, json.JSONDecodeError) as error:
            raise ValueError("Recovery target envelope is not UTF-8 JSON") from error
        if type(data) is not dict or set(data) != {"snapshot"}:
            raise ValueError("Recovery target envelope has an invalid field set")
        snapshot = _recovery_target_from_json(data["snapshot"])
        if (snapshot.actuator_id, snapshot.controlled_channel) != (actuator_id, controlled_channel):
            raise ValueError("Recovery target key differs from its envelope")
        if prepare_recovery_target_checkpoint(snapshot).envelope_bytes != encoded:
            raise ValueError("Recovery target envelope is not canonical JSON")
        result.append(snapshot)
    return tuple(result)
