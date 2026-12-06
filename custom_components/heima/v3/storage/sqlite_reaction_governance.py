"""Append-only Reaction configuration and authority governance history."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from sqlite3 import Connection
from types import MappingProxyType
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import ComposedGenerationManifest
from ..contracts.instants import EvidenceInstant
from ..runtime.reaction_authority import (
    COMMAND_IDS,
    INITIAL_AUTHORITY,
    ConsentAuthorityRequest,
    GovernanceCommandResult,
    GovernanceRejection,
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionAuthorityTransition,
    ReactionIdentity,
    decide_reaction_authority,
)
from .sqlite_composed_generation import StagedLayerRecord


def prepare_reaction_governance_schema(connection: Connection) -> None:
    """Create only durable common governance records, never action jobs."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reaction_roots_v1 (
            reaction_id TEXT PRIMARY KEY,
            initial_configuration_generation_id TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_when TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reaction_configurations_v1 (
            configuration_generation_id TEXT PRIMARY KEY,
            reaction_id TEXT NOT NULL REFERENCES reaction_roots_v1(reaction_id),
            generation_index INTEGER NOT NULL,
            reaction_descriptor_id TEXT NOT NULL,
            reaction_descriptor_version TEXT NOT NULL,
            definition_fingerprint TEXT NOT NULL,
            plan_fingerprint TEXT NOT NULL,
            staged_by TEXT NOT NULL,
            staged_when TEXT NOT NULL,
            UNIQUE(reaction_id, generation_index)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reaction_guard_profiles_v1 (
            guard_profile_generation_id TEXT PRIMARY KEY,
            guard_profile_id TEXT NOT NULL,
            generation_index INTEGER NOT NULL,
            definition_fingerprint TEXT NOT NULL,
            staged_by TEXT NOT NULL,
            staged_when TEXT NOT NULL,
            UNIQUE(guard_profile_id, generation_index)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reaction_authority_transitions_v1 (
            sequence INTEGER PRIMARY KEY,
            authority_transition_id TEXT NOT NULL UNIQUE,
            reaction_id TEXT NOT NULL REFERENCES reaction_roots_v1(reaction_id),
            configuration_generation_id TEXT NOT NULL,
            administrative_action_authorized INTEGER NOT NULL CHECK(administrative_action_authorized IN (0,1)),
            household_consent INTEGER CHECK(household_consent IN (0,1)),
            consent_granted_by TEXT,
            actor_ref TEXT NOT NULL,
            recorded_when TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE INDEX IF NOT EXISTS reaction_authority_latest_v1
            ON reaction_authority_transitions_v1(reaction_id, sequence DESC)"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS household_consent_authority_v1 (
            sequence INTEGER PRIMARY KEY,
            authority_generation_id TEXT NOT NULL UNIQUE,
            person_ids_bytes BLOB NOT NULL,
            dispositions_bytes BLOB NOT NULL,
            staged_by TEXT NOT NULL,
            staged_when TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS reaction_governance_operations_v1 (
            operation_id TEXT PRIMARY KEY,
            request_bytes BLOB NOT NULL,
            result_bytes BLOB NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS household_consent_dispositions_v1 (
            authority_generation_id TEXT NOT NULL,
            reaction_id TEXT NOT NULL,
            granted_by TEXT NOT NULL,
            disposition TEXT NOT NULL,
            PRIMARY KEY(authority_generation_id, reaction_id, granted_by)
        ) STRICT"""
    ).close()


def append_initial_reactions(
    connection: Connection,
    manifest: ComposedGenerationManifest,
    layer5: StagedLayerRecord,
    *,
    added_ids: frozenset[tuple[str, str]] | None = None,
    readded_ids: frozenset[tuple[str, str]] = frozenset(),
) -> None:
    """Persist root, generation zero and guard profile with the apply actor/time."""
    archive = json.loads(layer5.definition_bytes)
    for profile in archive.get("guard_profiles", ()):
        if (
            added_ids is not None
            and ("guard_profile", profile["guard_profile_id"]) not in added_ids
        ) or ("guard_profile", profile["guard_profile_id"]) in readded_ids:
            continue
        definition_bytes = canonical_json_bytes(profile["definition"])
        fingerprint = sha256(definition_bytes).hexdigest()
        profile_id = profile["guard_profile_id"]
        generation_id = (
            "guard-profile-" + sha256(canonical_json_bytes((profile_id, fingerprint))).hexdigest()
        )
        connection.execute(
            """INSERT INTO reaction_guard_profiles_v1 VALUES (?, ?, 0, ?, ?, ?)""",
            (
                generation_id,
                profile_id,
                fingerprint,
                manifest.actor_ref,
                manifest.effective_at,
            ),
        ).close()
    for definition in archive["definitions"]:
        if (added_ids is not None and ("reaction", definition["reaction_id"]) not in added_ids) or (
            "reaction",
            definition["reaction_id"],
        ) in readded_ids:
            continue
        reaction_id = definition["reaction_id"]
        configuration = definition["configuration"]
        plan_fingerprint = definition["plan_fingerprint"]
        fingerprint = _reaction_configuration_fingerprint(definition)
        generation_id = reaction_configuration_generation_id(definition)
        connection.execute(
            "INSERT INTO reaction_roots_v1 VALUES (?, ?, ?, ?)",
            (reaction_id, generation_id, manifest.actor_ref, manifest.effective_at),
        ).close()
        connection.execute(
            """INSERT INTO reaction_configurations_v1 VALUES
               (?, ?, 0, ?, ?, ?, ?, ?, ?)""",
            (
                generation_id,
                reaction_id,
                configuration["reaction_descriptor_id"],
                configuration["reaction_descriptor_version"],
                fingerprint,
                plan_fingerprint,
                manifest.actor_ref,
                manifest.effective_at,
            ),
        ).close()


def _reaction_configuration_fingerprint(definition: dict[str, object]) -> str:
    configuration = cast(dict[str, object], definition["configuration"])
    return sha256(
        canonical_json_bytes(
            (
                configuration["reaction_descriptor_id"],
                configuration["reaction_descriptor_version"],
                configuration["subject"],
                configuration,
                definition["plan_fingerprint"],
            )
        )
    ).hexdigest()


def reaction_configuration_generation_id(definition: dict[str, object]) -> str:
    """Use the staged successor id or the deterministic initial root id."""
    staged = definition.get("configuration_generation_id")
    if staged is not None:
        return cast(str, staged)
    return (
        "reaction-config-"
        + sha256(
            canonical_json_bytes(
                (definition["reaction_id"], _reaction_configuration_fingerprint(definition))
            )
        ).hexdigest()
    )


def append_reaction_successors(
    connection: Connection,
    manifest: ComposedGenerationManifest,
    layer5: StagedLayerRecord,
    replaced_ids: frozenset[str],
) -> None:
    """Append one contiguous configuration generation per replaced Reaction."""
    definitions = {
        item["reaction_id"]: item for item in json.loads(layer5.definition_bytes)["definitions"]
    }
    for reaction_id in sorted(replaced_ids):
        definition = definitions[reaction_id]
        previous = connection.execute(
            "SELECT generation_index FROM reaction_configurations_v1 "
            "WHERE reaction_id = ? ORDER BY generation_index DESC LIMIT 1",
            (reaction_id,),
        ).fetchone()
        if previous is None:
            raise ValueError("Replacement Reaction has no durable root")
        index = previous[0] + 1
        configuration = definition["configuration"]
        fingerprint = _reaction_configuration_fingerprint(definition)
        generation_id = definition["configuration_generation_id"]
        connection.execute(
            """INSERT INTO reaction_configurations_v1 VALUES
               (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                generation_id,
                reaction_id,
                index,
                configuration["reaction_descriptor_id"],
                configuration["reaction_descriptor_version"],
                fingerprint,
                definition["plan_fingerprint"],
                manifest.actor_ref,
                manifest.effective_at,
            ),
        ).close()


def append_guard_profile_successors(
    connection: Connection,
    manifest: ComposedGenerationManifest,
    layer5: StagedLayerRecord,
    profile_ids: frozenset[str],
) -> None:
    """Append changed or restored definitions to their existing profile roots."""
    profiles = {
        item["guard_profile_id"]: item
        for item in json.loads(layer5.definition_bytes)["guard_profiles"]
    }
    for profile_id in sorted(profile_ids):
        previous = connection.execute(
            "SELECT guard_profile_generation_id, generation_index FROM reaction_guard_profiles_v1 "
            "WHERE guard_profile_id = ? ORDER BY generation_index DESC LIMIT 1",
            (profile_id,),
        ).fetchone()
        if previous is None:
            raise ValueError("Successor guard profile has no durable root")
        fingerprint = sha256(canonical_json_bytes(profiles[profile_id]["definition"])).hexdigest()
        generation_id = (
            "guard-profile-"
            + sha256(canonical_json_bytes((profile_id, previous[0], fingerprint))).hexdigest()
        )
        connection.execute(
            "INSERT INTO reaction_guard_profiles_v1 VALUES (?, ?, ?, ?, ?, ?)",
            (
                generation_id,
                profile_id,
                previous[1] + 1,
                fingerprint,
                manifest.actor_ref,
                manifest.effective_at,
            ),
        ).close()


@dataclass(frozen=True, slots=True)
class RetainedReactionRoots:
    """Durable roots; each Reaction root maps to its head configuration generation id."""

    reactions: Mapping[str, str]
    guard_profiles: frozenset[str]


def read_retained_reaction_roots(connection: Connection) -> RetainedReactionRoots:
    reactions: dict[str, str] = {}
    roots = connection.execute("SELECT reaction_id FROM reaction_roots_v1").fetchall()
    for (reaction_id,) in roots:
        identity = read_reaction_identity(connection, reaction_id)
        if identity is None:
            raise ValueError("Retained Reaction root has no configuration generation")
        reactions[reaction_id] = identity.configuration_generation_id
    return RetainedReactionRoots(
        MappingProxyType(reactions),
        frozenset(
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT guard_profile_id FROM reaction_guard_profiles_v1"
            )
        ),
    )


def disable_removed_reactions(
    connection: Connection,
    manifest: ComposedGenerationManifest,
    removed_ids: frozenset[str],
) -> None:
    """Retain each root and append a disabled authority head in the same commit."""
    for reaction_id in sorted(removed_ids):
        identity = read_reaction_identity(connection, reaction_id)
        if identity is None:
            raise ValueError("Removed Reaction has no durable root")
        transition_id = (
            "reaction-authority-"
            + sha256(
                canonical_json_bytes((manifest.composed_generation_id, reaction_id, "remove"))
            ).hexdigest()
        )
        _append_transition(
            connection,
            ReactionAuthorityTransition(
                transition_id,
                reaction_id,
                identity.configuration_generation_id,
                False,
                False if identity.requires_household_consent else None,
                None,
                manifest.actor_ref,
                manifest.effective_at,
            ),
        )


def read_reaction_identity(connection: Connection, reaction_id: str) -> ReactionIdentity | None:
    row = connection.execute(
        """SELECT c.configuration_generation_id, c.reaction_descriptor_id
           FROM reaction_configurations_v1 AS c
           WHERE c.reaction_id = ? ORDER BY c.generation_index DESC LIMIT 1""",
        (reaction_id,),
    ).fetchone()
    if row is None:
        return None
    return ReactionIdentity(reaction_id, row[0], row[1] == "routine.actuation_bundle")


def read_reaction_authority(connection: Connection, reaction_id: str) -> ReactionAuthorityState:
    identity = read_reaction_identity(connection, reaction_id)
    if identity is None:
        return INITIAL_AUTHORITY
    row = connection.execute(
        """SELECT authority_transition_id, administrative_action_authorized,
                  household_consent, consent_granted_by
           FROM reaction_authority_transitions_v1
           WHERE reaction_id = ? AND configuration_generation_id = ?
           ORDER BY sequence DESC LIMIT 1""",
        (reaction_id, identity.configuration_generation_id),
    ).fetchone()
    if row is None:
        return ReactionAuthorityState(
            None, False, False if identity.requires_household_consent else None, None
        )
    return ReactionAuthorityState(
        row[0], bool(row[1]), None if row[2] is None else bool(row[2]), row[3]
    )


def read_current_reaction_authorities(
    connection: Connection,
) -> tuple[tuple[ReactionIdentity, ReactionAuthorityState], ...]:
    """Read the committed heads once at startup or after a governance change."""
    ids = (
        row[0]
        for row in connection.execute(
            "SELECT reaction_id FROM reaction_roots_v1 ORDER BY reaction_id"
        )
    )
    current = []
    for reaction_id in ids:
        identity = read_reaction_identity(connection, reaction_id)
        if identity is None:
            raise ValueError("Reaction root has no current configuration")
        current.append((identity, read_reaction_authority(connection, reaction_id)))
    return tuple(current)


def read_consent_authority(
    connection: Connection,
) -> tuple[str | None, tuple[str, ...]]:
    row = connection.execute(
        """SELECT authority_generation_id, person_ids_bytes
           FROM household_consent_authority_v1 ORDER BY sequence DESC LIMIT 1"""
    ).fetchone()
    if row is None:
        return None, ()
    return row[0], tuple(json.loads(row[1]))


def read_consent_authority_for_user(
    connection: Connection, actor_ref: str, resident_links: tuple[tuple[str, str], ...]
) -> bool:
    """Resolve committed authority through the current staged resident links."""
    _, person_ids = read_consent_authority(connection)
    return any(
        person_id in person_ids and user_id == actor_ref for person_id, user_id in resident_links
    )


def _read_result(encoded: bytes) -> GovernanceCommandResult:
    raw = json.loads(encoded)
    return GovernanceCommandResult(
        raw["operation_id"],
        raw["command_id"],
        raw["outcome"],
        tuple(raw["rejection_codes"]),
        tuple(raw["readiness_codes"]),
        raw["resulting_ref"],
    )


def _replay_or_conflict(
    connection: Connection, operation_id: str, command_id: str, request_bytes: bytes
) -> GovernanceCommandResult | None:
    row = connection.execute(
        "SELECT request_bytes, result_bytes FROM reaction_governance_operations_v1 WHERE operation_id = ?",
        (operation_id,),
    ).fetchone()
    if row is None:
        return None
    if row[0] != request_bytes:
        return GovernanceCommandResult(
            operation_id, command_id, "rejected", ("operation_id_conflict",), (), None
        )
    original = _read_result(row[1])
    if original.outcome == "rejected":
        return original
    return GovernanceCommandResult(
        original.operation_id,
        original.command_id,
        "idempotent_replay",
        original.rejection_codes,
        original.readiness_codes,
        original.resulting_ref,
    )


def _record_operation(
    connection: Connection,
    operation_id: str,
    request_bytes: bytes,
    result: GovernanceCommandResult,
) -> None:
    connection.execute(
        "INSERT INTO reaction_governance_operations_v1 VALUES (?, ?, ?)",
        (operation_id, request_bytes, canonical_json_bytes(result)),
    ).close()


def _append_transition(connection: Connection, transition: ReactionAuthorityTransition) -> None:
    connection.execute(
        """INSERT INTO reaction_authority_transitions_v1
           (authority_transition_id, reaction_id, configuration_generation_id,
            administrative_action_authorized, household_consent, consent_granted_by,
            actor_ref, recorded_when) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            transition.authority_transition_id,
            transition.reaction_id,
            transition.configuration_generation_id,
            int(transition.administrative_action_authorized),
            None if transition.household_consent is None else int(transition.household_consent),
            transition.consent_granted_by,
            transition.actor_ref,
            transition.recorded_when,
        ),
    ).close()


@dataclass(frozen=True, slots=True)
class WriteReactionAuthority:
    request: ReactionAuthorityRequest
    is_admin: bool
    resident_links: tuple[tuple[str, str], ...]
    recorded_when: EvidenceInstant

    def __call__(self, connection: Connection) -> tuple[GovernanceCommandResult, bool]:
        request_bytes = canonical_json_bytes(self.request)
        prior = _replay_or_conflict(
            connection,
            self.request.operation_id,
            COMMAND_IDS[self.request.command],
            request_bytes,
        )
        if prior is not None:
            return prior, False
        identity = read_reaction_identity(connection, self.request.reaction_id)
        current = read_reaction_authority(connection, self.request.reaction_id)
        has_resident_consent_authority = read_consent_authority_for_user(
            connection, self.request.actor_ref, self.resident_links
        )
        result, transition = decide_reaction_authority(
            identity,
            current,
            self.request,
            is_admin=self.is_admin,
            has_resident_consent_authority=has_resident_consent_authority,
            recorded_when=self.recorded_when,
        )
        if transition is not None:
            _append_transition(connection, transition)
        _record_operation(connection, self.request.operation_id, request_bytes, result)
        return result, True


@dataclass(frozen=True, slots=True)
class WriteConsentAuthority:
    request: ConsentAuthorityRequest
    is_admin: bool
    eligible_person_ids: frozenset[str]
    resident_links: tuple[tuple[str, str], ...]
    recorded_when: EvidenceInstant

    def __call__(self, connection: Connection) -> tuple[GovernanceCommandResult, bool]:
        request = self.request
        request_bytes = canonical_json_bytes(request)
        prior = _replay_or_conflict(
            connection,
            request.operation_id,
            "stage_household_consent_authority",
            request_bytes,
        )
        if prior is not None:
            return prior, False

        def reject(code: str) -> tuple[GovernanceCommandResult, bool]:
            result = GovernanceCommandResult(
                request.operation_id,
                "stage_household_consent_authority",
                "rejected",
                (cast(GovernanceRejection, code),),
                (),
                None,
            )
            _record_operation(connection, request.operation_id, request_bytes, result)
            return result, True

        if not self.is_admin:
            return reject("actor_unauthorized")
        current_id, current_ids = read_consent_authority(connection)
        if request.expected_authority_generation_id != current_id:
            return reject("stale_precondition")
        ids = request.person_ids
        if (
            not request.operation_id
            or not request.correlation_id
            or not request.actor_ref
            or len(ids) != len(set(ids))
            or tuple(sorted(ids)) != ids
            or not set(ids) <= self.eligible_person_ids
        ):
            return reject("validation_failed")
        removed = set(current_ids) - set(ids)
        grants = connection.execute(
            """SELECT reaction_id, consent_granted_by FROM reaction_authority_transitions_v1
               WHERE sequence IN (SELECT MAX(sequence) FROM reaction_authority_transitions_v1
                                  GROUP BY reaction_id)
               AND household_consent = 1 AND consent_granted_by IS NOT NULL"""
        ).fetchall()
        affected = {
            (reaction_id, granted_by)
            for reaction_id, granted_by in grants
            if any(
                person_id in removed and user_id == granted_by
                for person_id, user_id in self.resident_links
            )
        }
        supplied = {
            (reaction_id, granted_by) for reaction_id, granted_by, _ in request.dispositions
        }
        if len(supplied) != len(request.dispositions) or supplied != affected:
            return reject("consent_disposition_incomplete")
        if ids == current_ids and not request.dispositions:
            return reject("validation_failed")
        generation_id = "consent-authority-" + sha256(request_bytes).hexdigest()
        connection.execute(
            "INSERT INTO household_consent_authority_v1 "
            "(authority_generation_id, person_ids_bytes, dispositions_bytes, staged_by, staged_when) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                generation_id,
                canonical_json_bytes(ids),
                canonical_json_bytes(request.dispositions),
                request.actor_ref,
                self.recorded_when,
            ),
        ).close()
        for reaction_id, granted_by, disposition in request.dispositions:
            connection.execute(
                "INSERT INTO household_consent_dispositions_v1 VALUES (?, ?, ?, ?)",
                (generation_id, reaction_id, granted_by, disposition),
            ).close()
            if disposition == "revoke_current_consent":
                identity = read_reaction_identity(connection, reaction_id)
                if identity is None:
                    raise ValueError("Current consent references missing Reaction")
                current = read_reaction_authority(connection, reaction_id)
                transition = ReactionAuthorityTransition(
                    "reaction-authority-"
                    + sha256(canonical_json_bytes((generation_id, reaction_id))).hexdigest(),
                    reaction_id,
                    identity.configuration_generation_id,
                    current.administrative_action_authorized,
                    False,
                    None,
                    request.actor_ref,
                    self.recorded_when,
                )
                _append_transition(connection, transition)
        result = GovernanceCommandResult(
            request.operation_id,
            "stage_household_consent_authority",
            "applied",
            (),
            (),
            generation_id,
        )
        _record_operation(connection, request.operation_id, request_bytes, result)
        return result, True
