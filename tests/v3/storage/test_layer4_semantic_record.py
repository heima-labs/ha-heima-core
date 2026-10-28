"""Archive a genuinely staged Layer-4 definition generation."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    StagedSemanticStaticCandidate,
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer4_semantic_record,
)
from tests.v3.runtime.test_semantic_static_candidate import VERSIONS, candidate, room, sleep


def _stage(definitions, *, version=1):
    return stage_semantic_static_candidate(
        candidate(),
        definitions,
        core_versions={**VERSIONS, "room_occupancy": version},
        indirect_contracts=(),
    )


def test_record_retains_full_definitions_and_exact_generation_fingerprint():
    staged = _stage((room(), sleep()))
    record = stage_layer4_semantic_record("semantic-1", staged)
    envelope = json.loads(record.definition_bytes)
    archive = envelope["resolved_definitions"]
    assert record.ref.layer == "layer4"
    assert record.ref.generation_id == "semantic-1"
    assert record.ref.definition_fingerprint == staged.generation_fingerprint
    assert [item["definition"]["resolver_id"] for item in archive] == ["room", "sleep"]
    assert all("implementation_version" in item for item in archive)
    assert all("execution_fingerprint" in item for item in archive)
    assert envelope["archive_digest"] == sha256(canonical_json_bytes(archive)).hexdigest()


def test_empty_valid_semantic_generation_archives_as_empty_array():
    staged = _stage(())
    record = stage_layer4_semantic_record("semantic-empty", staged)
    assert json.loads(record.definition_bytes)["resolved_definitions"] == []
    assert record.ref.definition_fingerprint == staged.generation_fingerprint


def test_wrong_generation_digest_and_unstaged_candidate_reject():
    staged = _stage((room(),))
    corrupted = object.__new__(StagedSemanticStaticCandidate)
    object.__setattr__(corrupted, "resolved_definitions", staged.resolved_definitions)
    object.__setattr__(corrupted, "generation_fingerprint", "0" * 64)
    with pytest.raises(ValueError, match="generation fingerprint"):
        stage_layer4_semantic_record("semantic-1", corrupted)
    with pytest.raises(TypeError):
        stage_layer4_semantic_record("semantic-1", None)
    with pytest.raises(ValueError):
        stage_layer4_semantic_record("", staged)


def test_core_version_and_enabled_edit_change_record_identity():
    first = _stage((room(), sleep()))
    upgraded = _stage((room(), sleep()), version=2)
    disabled = _stage((room(), replace(sleep(), enabled=False)))
    records = [
        stage_layer4_semantic_record("semantic-1", item) for item in (first, upgraded, disabled)
    ]
    assert len({record.ref.definition_fingerprint for record in records}) == 3
    assert len({record.definition_bytes for record in records}) == 3


@settings(max_examples=12, deadline=None)
@given(st.booleans())
def test_definition_order_does_not_change_canonical_archive(reverse):
    definitions = (room(), sleep())
    staged = _stage(tuple(reversed(definitions)) if reverse else definitions)
    record = stage_layer4_semantic_record("semantic-1", staged)
    assert record == stage_layer4_semantic_record("semantic-1", _stage(definitions))
