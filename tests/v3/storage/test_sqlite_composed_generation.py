"""Atomic Layer 0 §4.7 configuration history mechanics."""

import sqlite3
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
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    prepare_composed_generation_schema,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

LAYERS = ("layer2", "layer3", "layer4", "layer5", "layer6")


def _refs(version=1):
    return tuple(
        LayerGenerationRef(layer, f"{layer}-{version}", f"{layer}-fp-{version}") for layer in LAYERS
    )


def _manifest(version=1, *, parent=None, refs=None):
    return ComposedGenerationManifest(
        f"composed-{version}",
        parent,
        _refs(version) if refs is None else refs,
        f"impact-{version}",
        (),
        "system",
        EvidenceInstant(f"2026-10-18T12:00:{version:02d}.000000+00:00"),
    )


def _records(refs):
    return tuple(
        stage_layer_record(ref, {"layer": ref.layer, "id": ref.generation_id}) for ref in refs
    )


def _writer(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    writer.run(prepare_composed_generation_schema)
    return writer


def test_first_composition_is_atomic_and_exact_replay_is_noop(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    manifest = _manifest()
    try:
        operation = ComposedGenerationWrite(manifest, _records(manifest.layers), ())
        assert writer.run(operation).inserted is True
        assert writer.run(operation).inserted is False
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (5,)
        assert connection.execute(
            "SELECT manifest_bytes FROM composed_generations_v1"
        ).fetchone() == (canonical_json_bytes(manifest),)


def test_new_composition_reuses_unchanged_layers_and_invalidates_atomically(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    second_refs = (
        LayerGenerationRef("layer2", "layer2-2", "layer2-fp-2"),
        *first.layers[1:],
    )
    second = _manifest(2, parent=first.composed_generation_id, refs=second_refs)
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        writer.run(
            lambda connection: connection.execute(
                "CREATE TABLE invalidated_test (id TEXT PRIMARY KEY) STRICT"
            ).close()
        )

        def invalidate(connection):
            connection.execute("INSERT INTO invalidated_test VALUES ('consumer-1')").close()

        operation = ComposedGenerationWrite(second, _records(second_refs[:1]), (invalidate,))
        result = writer.run(operation)
        assert result.inserted is True
        assert writer.run(operation).inserted is False
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (6,)
        assert connection.execute(
            "SELECT previous_composed_generation_id FROM composed_generations_v1 ORDER BY sequence DESC LIMIT 1"
        ).fetchone() == (first.composed_generation_id,)
        assert connection.execute("SELECT id FROM invalidated_test").fetchall() == [("consumer-1",)]


@pytest.mark.parametrize("failure", ["wrong_parent", "missing_layer", "invalidator"])
def test_failed_composition_leaves_prior_manifest_active(tmp_path, failure):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    second = _manifest(
        2, parent="wrong" if failure == "wrong_parent" else first.composed_generation_id
    )
    offered = () if failure == "missing_layer" else _records(second.layers)

    def invalidator(_connection):
        raise RuntimeError("invalidation failed")

    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        with pytest.raises((ValueError, RuntimeError)):
            writer.run(
                ComposedGenerationWrite(
                    second,
                    offered,
                    (invalidator,) if failure == "invalidator" else (),
                )
            )
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT composed_generation_id FROM composed_generations_v1"
        ).fetchall() == [(first.composed_generation_id,)]
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (5,)


def test_reusing_identity_with_different_content_is_rejected(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        changed = _manifest(refs=first.layers)
        changed = ComposedGenerationManifest(
            changed.composed_generation_id,
            changed.previous_composed_generation_id,
            changed.layers,
            "different-impact",
            changed.invalidated_dependents,
            changed.actor_ref,
            changed.effective_at,
        )
        with pytest.raises(ValueError, match="different content"):
            writer.run(ComposedGenerationWrite(changed, (), ()))
    finally:
        writer.close()


def test_staged_record_fingerprint_must_match_manifest_ref():
    manifest = _manifest()
    bad = LayerGenerationRef("layer2", "layer2-1", "different-fingerprint")
    with pytest.raises(ValueError, match="fingerprint differs"):
        ComposedGenerationWrite(
            manifest,
            (stage_layer_record(bad, {"id": "layer2-1"}),),
            (),
        )


@pytest.mark.parametrize("kind", ["outside", "duplicate"])
def test_new_records_must_be_distinct_members_of_manifest(kind):
    manifest = _manifest()
    first = _records(manifest.layers)[0]
    records = (
        (stage_layer_record(_refs(2)[0], {"id": "other"}),) if kind == "outside" else (first, first)
    )
    with pytest.raises(ValueError, match="absent or repeated"):
        ComposedGenerationWrite(manifest, records, ())


@pytest.mark.parametrize("invalidations", [[], (object(),)])
def test_invalidations_must_be_immutable_sql_callbacks(invalidations):
    with pytest.raises(TypeError, match="immutable SQL callbacks"):
        ComposedGenerationWrite(_manifest(), (), invalidations)


@pytest.mark.parametrize("kind", ["fingerprint", "definition"])
def test_referenced_existing_layer_identity_cannot_change(tmp_path, kind):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        if kind == "fingerprint":
            refs = (
                LayerGenerationRef("layer2", "layer2-1", "changed"),
                *first.layers[1:],
            )
            offered = ()
        else:
            refs = first.layers
            offered = (stage_layer_record(refs[0], {"changed": True}),)
        second = _manifest(2, parent=first.composed_generation_id, refs=refs)
        with pytest.raises(ValueError, match="different content"):
            writer.run(ComposedGenerationWrite(second, offered, ()))
    finally:
        writer.close()


def test_exact_manifest_replay_rejects_missing_referenced_record(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        writer.run(
            lambda connection: connection.execute(
                "DELETE FROM layer_generations_v1 WHERE layer = 'layer2'"
            ).close()
        )
        with pytest.raises(ValueError, match="absent layer generation"):
            writer.run(ComposedGenerationWrite(first, (), ()))
    finally:
        writer.close()


def test_exact_replay_rejects_inconsistent_indexed_manifest_time(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        writer.run(
            lambda connection: connection.execute(
                "UPDATE composed_generations_v1 SET effective_at = '2026-10-18T12:00:09.000000+00:00'"
            ).close()
        )
        with pytest.raises(ValueError, match="different content"):
            writer.run(ComposedGenerationWrite(first, (), ()))
    finally:
        writer.close()


def test_configuration_schema_and_write_require_explicit_transaction(tmp_path):
    path = tmp_path / "v3.sqlite3"
    with sqlite3.connect(path) as connection:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            prepare_composed_generation_schema(connection)
        connection.execute("BEGIN")
        prepare_composed_generation_schema(connection)
        connection.commit()
        manifest = _manifest()
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ComposedGenerationWrite(manifest, _records(manifest.layers), ())(connection)


def test_new_manifest_cannot_move_effective_cycle_time_backward(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest(2)
    earlier = _manifest(1, parent=first.composed_generation_id)
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        with pytest.raises(ValueError, match="earlier than active"):
            writer.run(ComposedGenerationWrite(earlier, _records(earlier.layers), ()))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM composed_generations_v1").fetchone() == (1,)


def test_two_commits_may_share_one_cycle_instant(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first = _manifest()
    next_shape = _manifest(2, parent=first.composed_generation_id)
    second = ComposedGenerationManifest(
        next_shape.composed_generation_id,
        next_shape.previous_composed_generation_id,
        next_shape.layers,
        next_shape.impact_fingerprint,
        next_shape.invalidated_dependents,
        next_shape.actor_ref,
        first.effective_at,
    )
    try:
        writer.run(ComposedGenerationWrite(first, _records(first.layers), ()))
        assert writer.run(ComposedGenerationWrite(second, _records(second.layers), ())).inserted
    finally:
        writer.close()


@given(extra=st.integers(min_value=1, max_value=4))
@settings(max_examples=4, deadline=None)
def test_property_every_successful_append_has_exactly_five_resolvable_refs(extra):
    with TemporaryDirectory(prefix="heima-v3-composition-property-") as directory:
        path = Path(directory) / "v3.sqlite3"
        writer = _writer(path)
        try:
            parent = None
            for version in range(1, extra + 2):
                manifest = _manifest(version, parent=parent)
                assert writer.run(
                    ComposedGenerationWrite(manifest, _records(manifest.layers), ())
                ).inserted
                parent = manifest.composed_generation_id
        finally:
            writer.close()
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM composed_generations_v1"
            ).fetchone() == (extra + 1,)
            assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (
                5 * (extra + 1),
            )
