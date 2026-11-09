"""A persisted manifest is only a candidate for complete layer staging."""

import json
import sqlite3
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.storage.read_composed_generation import (
    read_current_invalidated_dependents,
    read_latest_composed_generation,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    prepare_composed_generation_schema,
    stage_layer4_semantic_record,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.support.layer4_semantic_record import stage as _stage

EMPTY_SEMANTIC = _stage(())


def _manifest(version=1, *, parent=None):
    refs = tuple(
        LayerGenerationRef(
            f"layer{layer}",
            f"{layer}-{version}",
            sha256(canonical_json_bytes({"id": f"{layer}-{version}"})).hexdigest()
            if layer == 2
            else EMPTY_SEMANTIC.generation_fingerprint
            if layer == 4
            else f"fingerprint-{layer}-{version}",
        )
        for layer in range(2, 7)
    )
    return ComposedGenerationManifest(
        f"composed-{version}",
        parent,
        refs,
        stage_composed_impact(parent, refs, ()).fingerprint,
        (),
        "system",
        EvidenceInstant(f"2026-10-18T12:00:{version:02d}.000000+00:00"),
    )


def _write(path, versions=1):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    try:
        writer.run(prepare_composed_generation_schema)
        parent = None
        for version in range(1, versions + 1):
            manifest = _manifest(version, parent=parent)
            records = tuple(
                stage_layer4_semantic_record(ref.generation_id, EMPTY_SEMANTIC)
                if ref.layer == "layer4"
                else stage_layer_record(ref, {"id": ref.generation_id})
                for ref in manifest.layers
            )
            writer.run(ComposedGenerationWrite(manifest, records, ()))
            parent = manifest.composed_generation_id
    finally:
        writer.close()


def _read(path):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        return read_latest_composed_generation(connection)


def test_empty_history_has_no_candidate(tmp_path):
    path = tmp_path / "v3.sqlite3"
    _write(path, versions=0)
    assert _read(path) is None


def test_current_invalidations_fold_commit_events_until_each_definition_changes(tmp_path):
    path = tmp_path / "invalidations.sqlite3"
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    writer.run(prepare_composed_generation_schema)
    base_refs = _manifest().layers
    archives = (
        {
            "definitions": [{"reaction_id": "r", "plan_fingerprint": "plan"}],
            "guard_profiles": [{"guard_profile_id": "p", "definition": {"value": 1}}],
        },
        {
            "definitions": [
                {
                    "reaction_id": "r",
                    "configuration_generation_id": "g2",
                    "plan_fingerprint": "plan",
                }
            ],
            "guard_profiles": [{"guard_profile_id": "p", "definition": {"value": 1}}],
        },
        {
            "definitions": [
                {
                    "reaction_id": "r",
                    "configuration_generation_id": "g2",
                    "plan_fingerprint": "plan",
                }
            ],
            "guard_profiles": [{"guard_profile_id": "p", "definition": {"value": 2}}],
        },
    )
    expected = (
        frozenset(),
        frozenset({"layer5:r", "layer5:guard_profile:p"}),
        frozenset({"layer5:r", "layer5:guard_profile:p"}),
        frozenset({"layer5:guard_profile:p"}),
        frozenset(),
    )
    try:
        for index in range(1, 6):
            archive_index = 0 if index <= 3 else index - 3
            layer5_ref = LayerGenerationRef(
                "layer5", f"layer5-{archive_index}", f"fingerprint-5-{archive_index}"
            )
            refs = (*base_refs[:3], layer5_ref, base_refs[4])
            manifest = ComposedGenerationManifest(
                f"composed-{index}",
                None if index == 1 else f"composed-{index - 1}",
                refs,
                f"impact-{index}",
                ("layer5:guard_profile:p", "layer5:r") if index == 2 else (),
                "admin",
                EvidenceInstant(f"2026-10-18T12:00:{index:02d}.000000+00:00"),
            )
            records = (
                tuple(stage_layer_record(ref, {"id": ref.generation_id}) for ref in base_refs[:3])
                + (stage_layer_record(layer5_ref, archives[archive_index]),)
                + (stage_layer_record(base_refs[4], {"id": base_refs[4].generation_id}),)
                if index == 1
                else (stage_layer_record(layer5_ref, archives[archive_index]),)
                if index in (4, 5)
                else ()
            )
            writer.run(ComposedGenerationWrite(manifest, records, ()))
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert read_current_invalidated_dependents(connection) == expected[index - 1]
    finally:
        writer.close()


def test_persisted_impact_record_rejects_tampered_fingerprint(tmp_path):
    path = tmp_path / "impact-tamper.sqlite3"
    _write(path)
    manifest = _manifest()
    impact = stage_composed_impact(None, manifest.layers, ())
    encoded = json.loads(canonical_json_bytes(impact))
    encoded["fingerprint"] = "0" * 64
    with sqlite3.connect(path) as connection:
        connection.execute(
            "INSERT INTO composed_impacts_v1 (composed_generation_id, impact_bytes) VALUES (?, ?)",
            (manifest.composed_generation_id, canonical_json_bytes(encoded)),
        )
    with pytest.raises(ValueError, match="fingerprint differs from record"):
        _read(path)


@given(versions=st.integers(min_value=1, max_value=5))
@settings(max_examples=5, deadline=None)
def test_property_latest_record_has_five_exactly_referenced_layer_bytes(versions):
    with TemporaryDirectory(prefix="heima-v3-generation-read-") as directory:
        path = Path(directory) / "v3.sqlite3"
        _write(path, versions)
        candidate = _read(path)
        assert candidate is not None
        assert candidate.manifest.composed_generation_id == f"composed-{versions}"
        assert tuple(layer.ref for layer in candidate.layers) == candidate.manifest.layers
        assert all(
            layer.definition_bytes.startswith(b'{"archive_digest":')
            if layer.ref.layer == "layer4"
            else layer.definition_bytes.startswith(b'{"id":')
            for layer in candidate.layers
        )


@pytest.mark.parametrize("corruption", ("digest", "definition", "identity", "field_set"))
def test_layer4_archive_digest_and_generation_identity_are_verified(tmp_path, corruption):
    path = tmp_path / "v3.sqlite3"
    _write(path)
    original = _read(path)
    assert original is not None
    layer4 = original.layers[2]
    altered = json.loads(layer4.definition_bytes)
    if corruption == "digest":
        altered["archive_digest"] = "0" * 64
        expected = "archive payload digest"
    elif corruption == "definition":
        altered["resolved_definitions"].append({"unexpected": "resolver"})
        expected = "archive payload digest"
    elif corruption == "identity":
        altered["resolved_definitions"] = [
            {
                "definition": {"resolver_id": "tampered"},
                "implementation_version": 1,
                "zone_members": [],
                "execution_fingerprint": "0" * 64,
                "definition_fingerprint": "1" * 64,
            }
        ]
        altered["archive_digest"] = sha256(
            canonical_json_bytes(altered["resolved_definitions"])
        ).hexdigest()
        expected = "archive identity"
    else:
        altered["extra"] = True
        expected = "field set"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE layer_generations_v1 SET definition_bytes = ? WHERE layer = 'layer4'",
            (canonical_json_bytes(altered),),
        )
    with pytest.raises(ValueError, match=expected):
        _read(path)


@pytest.mark.parametrize(
    ("table", "set_clause", "expected"),
    [
        ("composed_generations_v1", "effective_at = '2026-10-18T12:00:09.000000+00:00'", "index"),
        ("composed_generations_v1", "manifest_bytes = x'7b7d'", "field set"),
        ("composed_generations_v1", "manifest_bytes = x'5b5d'", "field set"),
        (
            "composed_generations_v1",
            "manifest_bytes = x'7b2261223a312c2261223a327d'",
            "duplicate key",
        ),
        ("composed_generations_v1", "manifest_bytes = x'ff'", "UTF-8 JSON"),
        ("layer_generations_v1", "definition_fingerprint = 'wrong'", "fingerprint"),
        ("layer_generations_v1", "definition_bytes = x'7b20226964223a20317d'", "canonical"),
        (
            "layer_generations_v1",
            "definition_bytes = x'7b2261223a312c2261223a327d'",
            "duplicate key",
        ),
    ],
)
def test_corrupt_latest_composition_is_rejected(tmp_path, table, set_clause, expected):
    path = tmp_path / "v3.sqlite3"
    _write(path)
    with sqlite3.connect(path) as connection:
        connection.execute(f"UPDATE {table} SET {set_clause}")
    with pytest.raises((ValueError, TypeError), match=expected):
        _read(path)


def test_missing_referenced_layer_is_rejected(tmp_path):
    path = tmp_path / "v3.sqlite3"
    _write(path)
    with sqlite3.connect(path) as connection:
        connection.execute("DELETE FROM layer_generations_v1 WHERE layer = 'layer4'")
    with pytest.raises(ValueError, match="absent layer"):
        _read(path)


def test_canonical_layer2_bytes_with_wrong_digest_are_rejected(tmp_path):
    path = tmp_path / "v3.sqlite3"
    _write(path)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE layer_generations_v1 SET definition_bytes = ? WHERE layer = 'layer2'",
            (canonical_json_bytes({"id": "altered"}),),
        )
    with pytest.raises(ValueError, match="Layer-2 definition digest"):
        _read(path)


def test_read_requires_one_explicit_snapshot(tmp_path):
    path = tmp_path / "v3.sqlite3"
    _write(path)
    with (
        sqlite3.connect(path) as connection,
        pytest.raises(RuntimeError, match="explicit transaction"),
    ):
        read_latest_composed_generation(connection)
