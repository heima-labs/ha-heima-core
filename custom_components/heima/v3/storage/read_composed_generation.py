"""Strict storage read of a composition; layer staging still decides validity."""

import json
from dataclasses import dataclass
from hashlib import sha256
from sqlite3 import Connection
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.generations import (
    ComposedGenerationManifest,
    ConfigurationLayer,
    LayerGenerationRef,
)
from ..contracts.instants import validate_instant


@dataclass(frozen=True, slots=True)
class StoredLayerDefinition:
    ref: LayerGenerationRef
    definition_bytes: bytes


@dataclass(frozen=True, slots=True)
class UnvalidatedComposition:
    """Stored bytes and metadata, not a staged or active generation."""

    manifest: ComposedGenerationManifest
    layers: tuple[StoredLayerDefinition, ...]


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Configuration JSON contains a duplicate key")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ValueError(f"Configuration JSON contains a non-JSON number: {value}")


def _decode(encoded: bytes) -> object:
    if type(encoded) is not bytes:
        raise TypeError("Configuration record must contain bytes")
    try:
        value = json.loads(
            encoded.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Configuration record is not UTF-8 JSON") from error
    if canonical_json_bytes(value) != encoded:
        raise ValueError("Configuration record is not canonical JSON")
    return value


def _fields(value: object, required: frozenset[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != required:
        raise ValueError("Configuration record has an invalid field set")
    return cast(dict[str, object], value)


_REF_FIELDS = frozenset({"layer", "generation_id", "definition_fingerprint"})
_MANIFEST_FIELDS = frozenset(
    {
        "composed_generation_id",
        "previous_composed_generation_id",
        "layers",
        "impact_fingerprint",
        "invalidated_dependents",
        "actor_ref",
        "effective_at",
    }
)


def _manifest(encoded: bytes) -> ComposedGenerationManifest:
    data = _fields(_decode(encoded), _MANIFEST_FIELDS)
    raw_layers = data["layers"]
    raw_invalidations = data["invalidated_dependents"]
    if type(raw_layers) is not list or type(raw_invalidations) is not list:
        raise ValueError("Configuration manifest collections must be arrays")
    refs = []
    for item in raw_layers:
        ref_data = _fields(item, _REF_FIELDS)
        refs.append(
            LayerGenerationRef(
                cast(ConfigurationLayer, ref_data["layer"]),
                cast(str, ref_data["generation_id"]),
                cast(str, ref_data["definition_fingerprint"]),
            )
        )
    return ComposedGenerationManifest(
        composed_generation_id=cast(str, data["composed_generation_id"]),
        previous_composed_generation_id=cast(str | None, data["previous_composed_generation_id"]),
        layers=tuple(refs),
        impact_fingerprint=cast(str, data["impact_fingerprint"]),
        invalidated_dependents=tuple(cast(list[str], raw_invalidations)),
        actor_ref=cast(str, data["actor_ref"]),
        effective_at=validate_instant(data["effective_at"]),
    )


def _verify_layer4_archive(encoded: bytes, ref: LayerGenerationRef) -> None:
    """Verify the full archive and CA4-161 identity before bootstrap uses it."""
    envelope = _fields(_decode(encoded), frozenset({"archive_digest", "resolved_definitions"}))
    definitions = envelope["resolved_definitions"]
    digest = envelope["archive_digest"]
    if type(definitions) is not list or type(digest) is not str:
        raise ValueError("Layer-4 archive has invalid definitions or digest")
    if sha256(canonical_json_bytes(definitions)).hexdigest() != digest:
        raise ValueError("Layer-4 archive payload digest differs from definitions")
    identities: list[list[str]] = []
    for raw in definitions:
        item = _fields(
            raw,
            frozenset(
                {
                    "definition",
                    "implementation_version",
                    "zone_members",
                    "execution_fingerprint",
                    "definition_fingerprint",
                }
            ),
        )
        definition = item["definition"]
        if type(definition) is not dict:
            raise ValueError("Layer-4 archive has no resolver definition")
        resolver_id = definition.get("resolver_id")
        fingerprint = item["definition_fingerprint"]
        if type(resolver_id) is not str or type(fingerprint) is not str:
            raise ValueError("Layer-4 archive has invalid resolver identity")
        identities.append([resolver_id, fingerprint])
    if sha256(canonical_json_bytes(identities)).hexdigest() != ref.definition_fingerprint:
        raise ValueError("Layer-4 archive identity differs from generation fingerprint")


def read_latest_composed_generation(connection: Connection) -> UnvalidatedComposition | None:
    """Read one consistent latest snapshot inside the caller's transaction."""
    if not connection.in_transaction:
        raise RuntimeError("Configuration read requires an explicit transaction")
    row = connection.execute(
        """SELECT composed_generation_id, previous_composed_generation_id,
                  manifest_bytes, effective_at FROM composed_generations_v1
           ORDER BY sequence DESC LIMIT 1"""
    ).fetchone()
    if row is None:
        return None
    manifest = _manifest(row[2])
    if (
        manifest.composed_generation_id,
        manifest.previous_composed_generation_id,
        manifest.effective_at,
    ) != (row[0], row[1], row[3]):
        raise ValueError("Composed generation index differs from manifest")
    layers: list[StoredLayerDefinition] = []
    for ref in manifest.layers:
        stored = connection.execute(
            """SELECT definition_fingerprint, definition_bytes FROM layer_generations_v1
               WHERE layer = ? AND generation_id = ?""",
            (ref.layer, ref.generation_id),
        ).fetchone()
        if stored is None:
            raise ValueError("Composed generation references an absent layer")
        if stored[0] != ref.definition_fingerprint:
            raise ValueError("Composed generation layer fingerprint differs from record")
        _decode(stored[1])
        if ref.layer == "layer2" and sha256(stored[1]).hexdigest() != ref.definition_fingerprint:
            raise ValueError("Layer-2 definition digest differs from record")
        if ref.layer == "layer4":
            _verify_layer4_archive(stored[1], ref)
        layers.append(StoredLayerDefinition(ref, stored[1]))
    return UnvalidatedComposition(manifest, tuple(layers))
