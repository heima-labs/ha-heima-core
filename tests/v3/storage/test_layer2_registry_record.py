"""A staged Layer-2 candidate supplies exact bytes to composed history."""

from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.runtime.composed_impact import stage_composed_impact
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.storage.read_composed_generation import (
    read_latest_composed_generation,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    prepare_composed_generation_schema,
    stage_layer2_registry_record,
    stage_layer4_semantic_record,
    stage_layer_record,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.support.layer4_semantic_record import stage as _stage
from tests.v3.support.room_builders import stage_test_registry_candidate


def _candidate(name="Living"):
    definitions = RegistryDefinitions(
        (Room("living", "living", name, 0),),
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        GuestStayDefaults(("living",)),
    )
    snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return stage_test_registry_candidate(
        "layer2-g1", definitions, snapshot, core_channel_bindings=()
    )


def test_layer2_record_uses_exact_candidate_definition_and_rejects_tampering():
    candidate = _candidate()
    record = stage_layer2_registry_record(candidate)
    assert record.ref == LayerGenerationRef("layer2", "layer2-g1", candidate.definition_fingerprint)
    assert record.definition_bytes == candidate.definition_bytes
    assert sha256(record.definition_bytes).hexdigest() == record.ref.definition_fingerprint
    object.__setattr__(candidate, "definition_fingerprint", "0" * 64)
    with pytest.raises(ValueError, match="fingerprint differs"):
        stage_layer2_registry_record(candidate)
    object.__setattr__(candidate, "definition_fingerprint", record.ref.definition_fingerprint)
    object.__setattr__(candidate, "definition_bytes", "not-bytes")
    with pytest.raises(ValueError, match="fingerprint differs"):
        stage_layer2_registry_record(candidate)


def test_layer2_record_round_trips_through_atomic_composed_history(tmp_path):
    candidate = _candidate()
    record = stage_layer2_registry_record(candidate)
    semantic = _stage(())
    other_refs = tuple(
        LayerGenerationRef(
            f"layer{layer}",
            f"layer{layer}-g1",
            semantic.generation_fingerprint if layer == 4 else "test-fingerprint",
        )
        for layer in range(3, 7)
    )
    manifest = ComposedGenerationManifest(
        "composed-g1",
        None,
        (record.ref, *other_refs),
        stage_composed_impact(None, (record.ref, *other_refs), ()).fingerprint,
        (),
        "system",
        "2026-10-24T12:00:00.000000+00:00",
    )
    path = tmp_path / "v3.sqlite3"
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    try:
        writer.run(prepare_composed_generation_schema)
        result = writer.run(
            ComposedGenerationWrite(
                manifest,
                (
                    record,
                    *(
                        stage_layer4_semantic_record(ref.generation_id, semantic)
                        if ref.layer == "layer4"
                        else stage_layer_record(ref, {"test": ref.layer})
                        for ref in other_refs
                    ),
                ),
                (),
            )
        )
        assert result.inserted
        stored = writer.run(read_latest_composed_generation)
    finally:
        writer.close()
    assert stored is not None
    assert stored.manifest == manifest
    assert stored.layers[0].definition_bytes == candidate.definition_bytes


@settings(max_examples=15)
@given(st.text(alphabet="abc", min_size=1, max_size=12))
def test_property_display_definition_change_keeps_record_digest_bound(name):
    candidate = _candidate(name)
    record = stage_layer2_registry_record(candidate)
    assert record.ref.definition_fingerprint == sha256(record.definition_bytes).hexdigest()
    assert record.ref.generation_id == candidate.generation_id
