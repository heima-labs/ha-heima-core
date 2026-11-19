"""Atomic append-only composed manifest and layer-definition history."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from sqlite3 import Connection

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import ComposedGenerationManifest, LayerGenerationRef
from ..contracts.instants import parse_instant
from ..runtime.composed_impact import (
    ComposedImpactRecord,
    stage_composed_impact,
    validate_composed_impact_confirmation,
)
from ..runtime.registry_candidate import RegistryCandidate
from ..runtime.semantic_static_candidate import StagedSemanticStaticCandidate


def _transaction(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Composed configuration SQL requires an explicit transaction")


def prepare_composed_generation_schema(connection: Connection) -> None:
    """Prepare history only; no initial or synthetic active generation."""
    _transaction(connection)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS layer_generations_v1 (
            layer TEXT NOT NULL CHECK(layer IN ('layer2','layer3','layer4','layer5','layer6')),
            generation_id TEXT NOT NULL,
            definition_fingerprint TEXT NOT NULL,
            definition_bytes BLOB NOT NULL,
            PRIMARY KEY(layer, generation_id)
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS composed_generations_v1 (
            sequence INTEGER PRIMARY KEY,
            composed_generation_id TEXT NOT NULL UNIQUE,
            previous_composed_generation_id TEXT,
            manifest_bytes BLOB NOT NULL,
            effective_at TEXT NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE TABLE IF NOT EXISTS composed_impacts_v1 (
            composed_generation_id TEXT PRIMARY KEY,
            impact_bytes BLOB NOT NULL,
            FOREIGN KEY(composed_generation_id) REFERENCES composed_generations_v1(composed_generation_id)
        ) STRICT"""
    ).close()


@dataclass(frozen=True, slots=True, init=False)
class StagedLayerRecord:
    """Detached canonical definition from one layer's completed staging pass."""

    ref: LayerGenerationRef
    definition_bytes: bytes

    def __init__(self) -> None:
        raise TypeError("Stage a layer record from its canonical definition")


def stage_layer_record(ref: LayerGenerationRef, definition: object) -> StagedLayerRecord:
    LayerGenerationRef.__post_init__(ref)
    encoded = canonical_json_bytes(definition)
    record = object.__new__(StagedLayerRecord)
    object.__setattr__(record, "ref", ref)
    object.__setattr__(record, "definition_bytes", encoded)
    return record


def stage_layer2_registry_record(candidate: RegistryCandidate) -> StagedLayerRecord:
    """Bind one validated C1 candidate to its exact durable layer definition."""
    encoded = candidate.definition_bytes
    fingerprint = candidate.definition_fingerprint
    if type(encoded) is not bytes or sha256(encoded).hexdigest() != fingerprint:
        raise ValueError("Layer-2 definition fingerprint differs from its canonical bytes")
    ref = LayerGenerationRef("layer2", candidate.generation_id, fingerprint)
    record = object.__new__(StagedLayerRecord)
    object.__setattr__(record, "ref", ref)
    object.__setattr__(record, "definition_bytes", encoded)
    return record


def stage_layer4_semantic_record(
    generation_id: str, candidate: StagedSemanticStaticCandidate
) -> StagedLayerRecord:
    """Archive full resolved definitions and verify their generation identity.

    CA4-161 defines the generation digest over sorted resolver-id and
    definition-fingerprint pairs, not over the full archive envelope. Preserve
    the resolved definitions for future bootstrap restaging; full composed
    validation and activation remain separate obligations.
    """
    if not generation_id:
        raise ValueError("Layer-4 record needs a generation id")
    fingerprint_payload = [
        [item.definition.resolver_id, item.definition_fingerprint]
        for item in candidate.resolved_definitions
    ]
    if (
        sha256(canonical_json_bytes(fingerprint_payload)).hexdigest()
        != candidate.generation_fingerprint
    ):
        raise ValueError("Layer-4 generation fingerprint differs from resolved definitions")
    definitions = canonical_json_bytes(candidate.resolved_definitions)
    encoded = canonical_json_bytes(
        {
            "archive_digest": sha256(definitions).hexdigest(),
            "resolved_definitions": candidate.resolved_definitions,
        }
    )
    ref = LayerGenerationRef("layer4", generation_id, candidate.generation_fingerprint)
    record = object.__new__(StagedLayerRecord)
    object.__setattr__(record, "ref", ref)
    object.__setattr__(record, "definition_bytes", encoded)
    return record


@dataclass(frozen=True, slots=True)
class ComposedGenerationWriteResult:
    manifest: ComposedGenerationManifest
    inserted: bool


@dataclass(frozen=True, slots=True)
class ConfirmedComposedGenerationWrite:
    """Run reviewed-impact freshness checks in the manifest SQL transaction."""

    write: "ComposedGenerationWrite"
    impact: ComposedImpactRecord
    reviewed_fingerprint: str | None

    def __post_init__(self) -> None:
        self.write.__post_init__()
        manifest = self.write.manifest
        if (
            manifest.previous_composed_generation_id != self.impact.base_composed_generation_id
            or manifest.layers != self.impact.candidate_layers
            or manifest.impact_fingerprint != self.impact.fingerprint
        ):
            raise ValueError("Manifest differs from its reviewed impact preview")
        validate_composed_impact_confirmation(
            self.impact.base_composed_generation_id,
            self.impact,
            self.impact.fingerprint,
        )

    def __call__(self, connection: Connection) -> ComposedGenerationWriteResult:
        self.__post_init__()
        _transaction(connection)
        existing = connection.execute(
            "SELECT 1 FROM composed_generations_v1 WHERE composed_generation_id = ?",
            (self.write.manifest.composed_generation_id,),
        ).fetchone()
        if existing is not None:
            result = self.write(connection)
            self._persist_impact(connection, result)
            return result
        latest = connection.execute(
            "SELECT composed_generation_id FROM composed_generations_v1 ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        validate_composed_impact_confirmation(
            None if latest is None else latest[0],
            self.impact,
            self.reviewed_fingerprint,
        )
        result = self.write(connection)
        self._persist_impact(connection, result)
        return result

    def _persist_impact(
        self, connection: Connection, result: ComposedGenerationWriteResult
    ) -> None:
        _persist_impact(connection, result, self.impact)


def _persist_impact(
    connection: Connection,
    result: ComposedGenerationWriteResult,
    impact: ComposedImpactRecord,
) -> None:
    encoded = canonical_json_bytes(impact)
    prior = connection.execute(
        "SELECT impact_bytes FROM composed_impacts_v1 WHERE composed_generation_id = ?",
        (result.manifest.composed_generation_id,),
    ).fetchone()
    if prior is None:
        connection.execute(
            "INSERT INTO composed_impacts_v1 (composed_generation_id, impact_bytes) VALUES (?, ?)",
            (result.manifest.composed_generation_id, encoded),
        ).close()
    elif prior[0] != encoded:
        raise ValueError("Composed impact record differs from prior commit")


@dataclass(frozen=True, slots=True)
class SystemComposedGenerationWrite:
    """Apply an unreviewed bootstrap upgrade against the latest stored base."""

    write: "ComposedGenerationWrite"
    impact: ComposedImpactRecord

    def __post_init__(self) -> None:
        self.write.__post_init__()
        manifest = self.write.manifest
        if manifest.actor_ref != "system" or (
            manifest.previous_composed_generation_id != self.impact.base_composed_generation_id
            or manifest.layers != self.impact.candidate_layers
            or manifest.impact_fingerprint != self.impact.fingerprint
        ):
            raise ValueError("System manifest differs from its bootstrap impact")
        if (
            stage_composed_impact(
                self.impact.base_composed_generation_id,
                self.impact.candidate_layers,
                self.impact.entries,
            )
            != self.impact
        ):
            raise ValueError("Bootstrap impact is not canonical")

    def __call__(self, connection: Connection) -> ComposedGenerationWriteResult:
        self.__post_init__()
        _transaction(connection)
        result = self.write(connection)
        _persist_impact(connection, result, self.impact)
        return result


@dataclass(frozen=True, slots=True)
class ComposedGenerationWrite:
    """One trusted SQL unit, including owning-layer invalidation callbacks.

    Candidate staging, impact confirmation, actor authentication and cycle-clock
    authority are caller obligations. A result becomes durable only after the
    writer host returns its matched completion. No pointer swap happens here.
    """

    manifest: ComposedGenerationManifest
    new_layer_records: tuple[StagedLayerRecord, ...]
    invalidations: tuple[Callable[[Connection], None], ...]

    def __post_init__(self) -> None:
        ComposedGenerationManifest.__post_init__(self.manifest)
        if not all((callable(callback) for callback in self.invalidations)):
            raise ValueError("Layer invalidations require immutable SQL callbacks")
        allowed = {(ref.layer, ref.generation_id): ref for ref in self.manifest.layers}
        seen: set[tuple[str, str]] = set()
        for record in self.new_layer_records:
            key = (record.ref.layer, record.ref.generation_id)
            if key not in allowed or key in seen:
                raise ValueError("New layer record is absent or repeated in manifest")
            if record.ref != allowed[key]:
                raise ValueError("Layer record fingerprint differs from manifest")
            seen.add(key)

    def __call__(self, connection: Connection) -> ComposedGenerationWriteResult:
        self.__post_init__()
        _transaction(connection)
        encoded = canonical_json_bytes(self.manifest)
        cursor = connection.execute(
            """SELECT manifest_bytes, previous_composed_generation_id, effective_at
               FROM composed_generations_v1 WHERE composed_generation_id = ?""",
            (self.manifest.composed_generation_id,),
        )
        try:
            same_id = cursor.fetchone()
        finally:
            cursor.close()
        if same_id is not None:
            if same_id != (
                encoded,
                self.manifest.previous_composed_generation_id,
                self.manifest.effective_at,
            ):
                raise ValueError("Composed generation ID already has different content")
            self._check_referenced_records(connection, insert_new=False)
            return ComposedGenerationWriteResult(self.manifest, False)

        cursor = connection.execute(
            """SELECT composed_generation_id, effective_at FROM composed_generations_v1
               ORDER BY sequence DESC LIMIT 1"""
        )
        try:
            latest = cursor.fetchone()
        finally:
            cursor.close()
        expected_parent = None if latest is None else latest[0]
        if self.manifest.previous_composed_generation_id != expected_parent:
            raise ValueError("Composed generation base is not latest")
        if latest is not None and parse_instant(self.manifest.effective_at) < parse_instant(
            latest[1]
        ):
            raise ValueError("Composed effective time is earlier than active")
        self._check_referenced_records(connection, insert_new=True)
        for invalidate in self.invalidations:
            invalidate(connection)
        connection.execute(
            """INSERT INTO composed_generations_v1
               (composed_generation_id, previous_composed_generation_id, manifest_bytes, effective_at)
               VALUES (?, ?, ?, ?)""",
            (
                self.manifest.composed_generation_id,
                expected_parent,
                encoded,
                self.manifest.effective_at,
            ),
        ).close()
        return ComposedGenerationWriteResult(self.manifest, True)

    def _check_referenced_records(self, connection: Connection, *, insert_new: bool) -> None:
        offered = {
            (record.ref.layer, record.ref.generation_id): record
            for record in self.new_layer_records
        }
        for ref in self.manifest.layers:
            key = (ref.layer, ref.generation_id)
            record = offered.get(key)
            cursor = connection.execute(
                """SELECT definition_fingerprint, definition_bytes
                   FROM layer_generations_v1 WHERE layer = ? AND generation_id = ?""",
                key,
            )
            try:
                stored = cursor.fetchone()
            finally:
                cursor.close()
            if stored is None:
                if record is None or not insert_new:
                    raise ValueError("Manifest references an absent layer generation")
                connection.execute(
                    """INSERT INTO layer_generations_v1
                       (layer, generation_id, definition_fingerprint, definition_bytes)
                       VALUES (?, ?, ?, ?)""",
                    (*key, ref.definition_fingerprint, record.definition_bytes),
                ).close()
            elif stored[0] != ref.definition_fingerprint or (
                record is not None and stored[1] != record.definition_bytes
            ):
                raise ValueError("Layer generation ID already has different content")
