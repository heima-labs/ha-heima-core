"""Atomic declaration audit and revision-checked panel command storage."""

import json
from dataclasses import dataclass
from sqlite3 import Connection
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, validate_instant
from ..runtime.guest_stay import HouseholdDeclaration


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Household declaration SQL needs an explicit transaction")


def prepare_household_declaration_schema(connection: Connection) -> None:
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS household_declaration_audit_v1 (
            sequence INTEGER PRIMARY KEY,
            operation_id TEXT NOT NULL UNIQUE CHECK(operation_id <> ''),
            declaration_id TEXT NOT NULL CHECK(declaration_id <> ''),
            revision INTEGER NOT NULL CHECK(revision > 0),
            action TEXT NOT NULL CHECK(action IN ('declare', 'end')),
            actor_ref TEXT NOT NULL CHECK(actor_ref <> ''),
            request_bytes BLOB NOT NULL,
            declaration_bytes BLOB NOT NULL,
            UNIQUE(declaration_id, revision)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE INDEX IF NOT EXISTS household_declaration_latest_v1
            ON household_declaration_audit_v1(declaration_id, revision DESC)"""
    ).close()


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate household declaration JSON key")
        result[key] = value
    return result


def _decode(encoded: bytes) -> HouseholdDeclaration:
    raw = json.loads(encoded, object_pairs_hook=_unique)
    if type(raw) is not dict or canonical_json_bytes(raw) != encoded:
        raise ValueError("Stored household declaration is not canonical")
    expected = {
        "declaration_id",
        "fact_type",
        "start",
        "end",
        "guest_room_ids",
        "declared_by",
        "revision",
    }
    if set(raw) != expected or type(raw["guest_room_ids"]) is not list:
        raise ValueError("Stored household declaration has the wrong shape")
    start = validate_instant(raw["start"])
    end = None if raw["end"] is None else validate_instant(raw["end"])
    declaration = HouseholdDeclaration(
        raw["declaration_id"],
        raw["fact_type"],
        start,
        end,
        tuple(raw["guest_room_ids"]),
        raw["declared_by"],
        raw["revision"],
    )
    declaration.__post_init__()
    return declaration


def _operation_id(value: str) -> None:
    if type(value) is not str or not value:
        raise ValueError("Household operation id must be nonempty text")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class DeclarationWriteResult:
    declaration: HouseholdDeclaration
    inserted: bool


@dataclass(frozen=True, slots=True)
class WriteHouseholdDeclaration:
    operation_id: str
    declaration: HouseholdDeclaration
    previous: HouseholdDeclaration | None = None
    ended_by: str | None = None

    def __post_init__(self) -> None:
        _operation_id(self.operation_id)
        if type(self.declaration) is not HouseholdDeclaration:
            raise TypeError("Household write needs a concrete declaration")
        self.declaration.__post_init__()
        if self.previous is None:
            if self.declaration.revision != 1 or self.ended_by is not None:
                raise ValueError("New declaration needs revision one and no end actor")
        else:
            if type(self.previous) is not HouseholdDeclaration:
                raise TypeError("Household end needs a concrete previous declaration")
            self.previous.__post_init__()
            if self.declaration.revision != self.previous.revision + 1:
                raise ValueError("Household end revision must advance once")
            if (
                self.declaration.declaration_id != self.previous.declaration_id
                or self.declaration.fact_type != self.previous.fact_type
                or self.declaration.start != self.previous.start
                or self.declaration.guest_room_ids != self.previous.guest_room_ids
                or self.declaration.declared_by != self.previous.declared_by
                or self.declaration.end is None
                or self.declaration.end == self.previous.end
                or (self.previous.end is not None and self.declaration.end >= self.previous.end)
            ):
                raise ValueError("Household end may change only end and revision")
            if type(self.ended_by) is not str or not self.ended_by:
                raise ValueError("Household end needs an actor reference")
            canonical_json_bytes(self.ended_by)

    def __call__(self, connection: Connection) -> DeclarationWriteResult:
        self.__post_init__()
        _transaction(connection)
        action = "declare" if self.previous is None else "end"
        actor_ref = self.declaration.declared_by if self.ended_by is None else self.ended_by
        request = canonical_json_bytes(
            {
                "action": action,
                "actor_ref": actor_ref,
                "declaration": self.declaration,
                "previous": self.previous,
            }
        )
        existing = connection.execute(
            "SELECT request_bytes, declaration_bytes FROM household_declaration_audit_v1 WHERE operation_id = ?",
            (self.operation_id,),
        ).fetchone()
        if existing is not None:
            if existing[0] != request:
                raise ValueError("Household operation id was reused with different content")
            return DeclarationWriteResult(_decode(existing[1]), False)
        latest = connection.execute(
            """SELECT revision, declaration_bytes FROM household_declaration_audit_v1
               WHERE declaration_id = ? ORDER BY revision DESC LIMIT 1""",
            (self.declaration.declaration_id,),
        ).fetchone()
        if self.previous is None:
            if latest is not None:
                raise ValueError("Household declaration id already exists")
        elif latest is None or latest != (
            self.previous.revision,
            canonical_json_bytes(self.previous),
        ):
            raise ValueError("Stale household declaration revision")
        encoded = canonical_json_bytes(self.declaration)
        connection.execute(
            """INSERT INTO household_declaration_audit_v1
               (operation_id, declaration_id, revision, action, actor_ref,
                request_bytes, declaration_bytes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                self.operation_id,
                self.declaration.declaration_id,
                self.declaration.revision,
                action,
                actor_ref,
                request,
                encoded,
            ),
        ).close()
        return DeclarationWriteResult(self.declaration, True)


def read_current_household_declarations(
    connection: Connection, *, at: EvidenceInstant
) -> tuple[HouseholdDeclaration, ...]:
    """Rehydrate active declarations from latest audit revisions after restart."""
    _transaction(connection)
    validate_instant(at)
    rows = connection.execute(
        """SELECT audit.declaration_bytes FROM household_declaration_audit_v1 AS audit
           WHERE audit.revision = (
               SELECT MAX(newer.revision) FROM household_declaration_audit_v1 AS newer
               WHERE newer.declaration_id = audit.declaration_id
           ) ORDER BY audit.declaration_id"""
    ).fetchall()
    decoded = tuple(_decode(cast(bytes, row[0])) for row in rows)
    return tuple(
        item for item in decoded if item.start <= at and (item.end is None or at < item.end)
    )
