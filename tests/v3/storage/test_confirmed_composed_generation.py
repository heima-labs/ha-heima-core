"""Reviewed impact is checked inside the atomic composition transaction."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
)
from custom_components.heima.v3.runtime.composed_impact import (
    ComposedImpactEntry,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    ConfirmedComposedGenerationWrite,
    prepare_composed_generation_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.support.confirmed_composed_generation import write as _write


def _writer(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    writer.run(prepare_composed_generation_schema)
    return writer


def test_matching_review_commits_once_and_exact_replay_is_noop(tmp_path):
    entry = ComposedImpactEntry("layer5", "reaction.a", "breaking", "sensor removed")
    write, impact = _write(impact_entries=(entry,))
    writer = _writer(tmp_path / "v3.sqlite3")
    try:
        operation = ConfirmedComposedGenerationWrite(write, impact, impact.fingerprint)
        assert writer.run(operation).inserted
        assert not writer.run(operation).inserted
        with sqlite3.connect(tmp_path / "v3.sqlite3") as connection:
            assert connection.execute(
                "SELECT impact_bytes FROM composed_impacts_v1 WHERE composed_generation_id = ?",
                (write.manifest.composed_generation_id,),
            ).fetchone() == (canonical_json_bytes(impact),)
    finally:
        writer.close()


@pytest.mark.parametrize("reviewed", [None, "stale"])
def test_missing_or_wrong_review_leaves_no_manifest_or_layer_records(tmp_path, reviewed):
    entry = ComposedImpactEntry("layer5", "reaction.a", "breaking", "sensor removed")
    write, impact = _write(impact_entries=(entry,))
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    try:
        with pytest.raises(ValueError, match="confirmation|differs from current preview"):
            writer.run(ConfirmedComposedGenerationWrite(write, impact, reviewed))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM composed_generations_v1").fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM composed_impacts_v1").fetchone() == (0,)


def test_stale_base_rejects_before_writing_a_second_composition(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first, first_impact = _write()
    stale, stale_impact = _write(version=2)
    try:
        assert writer.run(ConfirmedComposedGenerationWrite(first, first_impact, None)).inserted
        with pytest.raises(ValueError, match="no longer active"):
            writer.run(ConfirmedComposedGenerationWrite(stale, stale_impact, None))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM composed_generations_v1").fetchone() == (1,)
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (5,)


def test_empty_impact_still_rejects_stale_nonnull_base_inside_sql_transaction(tmp_path):
    path = tmp_path / "v3.sqlite3"
    writer = _writer(path)
    first, first_impact = _write()
    current, current_impact = _write(base="composed-1", version=2)
    stale, stale_impact = _write(base="composed-1", version=3)
    assert not stale_impact.entries
    try:
        writer.run(ConfirmedComposedGenerationWrite(first, first_impact, None))
        writer.run(ConfirmedComposedGenerationWrite(current, current_impact, None))
        with pytest.raises(ValueError, match="no longer active"):
            writer.run(ConfirmedComposedGenerationWrite(stale, stale_impact, None))
    finally:
        writer.close()
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT composed_generation_id FROM composed_generations_v1 ORDER BY sequence"
        ).fetchall() == [("composed-1",), ("composed-2",)]
        assert connection.execute("SELECT count(*) FROM layer_generations_v1").fetchone() == (10,)


def test_manifest_cannot_swap_preview_fingerprint_or_layer_refs():
    write, impact = _write()
    changed = ComposedGenerationManifest(
        write.manifest.composed_generation_id,
        write.manifest.previous_composed_generation_id,
        write.manifest.layers,
        "other",
        (),
        "admin",
        write.manifest.effective_at,
    )
    with pytest.raises(ValueError, match="Manifest differs"):
        ConfirmedComposedGenerationWrite(
            ComposedGenerationWrite(changed, write.new_layer_records, ()), impact, None
        )


def test_manifest_cannot_swap_preview_base_with_same_layer_refs():
    write, impact = _write(base="composed-1", version=2)
    manifest = write.manifest
    changed = ComposedGenerationManifest(
        manifest.composed_generation_id,
        "different-base",
        manifest.layers,
        manifest.impact_fingerprint,
        manifest.invalidated_dependents,
        manifest.actor_ref,
        manifest.effective_at,
    )
    with pytest.raises(ValueError, match="Manifest differs"):
        ConfirmedComposedGenerationWrite(
            ComposedGenerationWrite(changed, write.new_layer_records, ()), impact, None
        )


@given(st.integers(min_value=0, max_value=4), st.booleans())
@settings(max_examples=12, deadline=None)
def test_property_sql_write_requires_review_exactly_when_impact_is_nonempty(count, reviewed):
    entries = tuple(
        ComposedImpactEntry("layer5", f"reaction-{number}", "semantic_only", "sensor changed")
        for number in range(count)
    )
    write, impact = _write(impact_entries=entries)
    with TemporaryDirectory(prefix="heima-v3-impact-") as directory:
        path = Path(directory) / "v3.sqlite3"
        writer = _writer(path)
        try:
            operation = ConfirmedComposedGenerationWrite(
                write, impact, impact.fingerprint if reviewed else None
            )
            if count and not reviewed:
                with pytest.raises(ValueError, match="requires administrator confirmation"):
                    writer.run(operation)
            else:
                assert writer.run(operation).inserted
        finally:
            writer.close()
        with sqlite3.connect(path) as connection:
            expected = 0 if count and not reviewed else 1
            assert connection.execute(
                "SELECT count(*) FROM composed_generations_v1"
            ).fetchone() == (expected,)
