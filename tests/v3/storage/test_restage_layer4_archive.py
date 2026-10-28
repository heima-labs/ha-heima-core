"""Restage stored semantic definitions against current core and Layer-2 inputs."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_layer4_archive import restage_layer4_archive
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer4_semantic_record,
)
from tests.v3.runtime.test_registry_candidate import _definitions
from tests.v3.runtime.test_registry_candidate import _stage as _stage_layer2
from tests.v3.runtime.test_semantic_static_candidate import (
    VERSIONS,
    candidate,
    room,
    signal,
    sleep,
)
from tests.v3.storage.test_layer4_semantic_record import _stage


def _stored(definitions):
    record = stage_layer4_semantic_record("semantic-1", _stage(definitions))
    return StoredLayerDefinition(record.ref, record.definition_bytes)


def test_identical_restage_rebuilds_semantics_without_activation():
    stored = _stored((room(), sleep()))
    result = restage_layer4_archive(
        stored, candidate(), core_versions=VERSIONS, indirect_contracts=()
    )
    assert result.candidate.generation_fingerprint == stored.ref.definition_fingerprint
    assert result.changed_resolver_ids == ()
    assert [item.definition.resolver_id for item in result.candidate.resolved_definitions] == [
        "room",
        "sleep",
    ]


def test_empty_semantic_archive_restages_without_resolvers():
    stored = _stored(())
    result = restage_layer4_archive(
        stored, candidate(), core_versions=VERSIONS, indirect_contracts=()
    )
    assert result.candidate.resolved_definitions == ()
    assert result.changed_resolver_ids == ()


def test_core_kind_upgrade_recomputes_one_resolver_identity():
    stored = _stored((room(), sleep()))
    result = restage_layer4_archive(
        stored,
        candidate(),
        core_versions={**VERSIONS, "room_occupancy": 2},
        indirect_contracts=(),
    )
    assert result.changed_resolver_ids == ("room",)
    assert result.candidate.generation_fingerprint != stored.ref.definition_fingerprint


def test_missing_current_core_kind_blocks_restage():
    stored = _stored((room(),))
    with pytest.raises(ValueError, match="not registered"):
        restage_layer4_archive(
            stored,
            candidate(),
            core_versions={
                key: version for key, version in VERSIONS.items() if key != "room_occupancy"
            },
            indirect_contracts=(),
        )


def test_removed_layer2_input_blocks_restage():
    stored = _stored((room(),))
    changed = _stage_layer2(_definitions())
    with pytest.raises(ValueError, match="Layer-2 state claim"):
        restage_layer4_archive(
            stored,
            changed,
            core_versions=VERSIONS,
            indirect_contracts=(),
        )


def test_signal_contract_upgrade_recomputes_routed_resolver_identity():
    staged = stage_semantic_static_candidate(
        candidate(), (room(), sleep()), core_versions=VERSIONS, indirect_contracts=(signal(),)
    )
    record = stage_layer4_semantic_record("semantic-1", staged)
    result = restage_layer4_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes),
        candidate(),
        core_versions=VERSIONS,
        indirect_contracts=(replace(signal(), contract_version=2),),
    )
    assert result.changed_resolver_ids == ("sleep",)


def test_malformed_archived_resolved_metadata_rejects_even_with_matching_digest():
    stored = _stored((room(),))
    envelope = json.loads(stored.definition_bytes)
    envelope["resolved_definitions"][0]["implementation_version"] = "old"
    envelope["archive_digest"] = sha256(
        canonical_json_bytes(envelope["resolved_definitions"])
    ).hexdigest()
    altered = StoredLayerDefinition(stored.ref, canonical_json_bytes(envelope))
    with pytest.raises(ValueError, match="resolved metadata"):
        restage_layer4_archive(altered, candidate(), core_versions=VERSIONS, indirect_contracts=())


def test_corrupt_archive_digest_blocks_restage():
    stored = _stored((room(),))
    envelope = json.loads(stored.definition_bytes)
    envelope["archive_digest"] = "0" * 64
    altered = StoredLayerDefinition(stored.ref, canonical_json_bytes(envelope))
    with pytest.raises(ValueError, match="archive payload digest"):
        restage_layer4_archive(altered, candidate(), core_versions=VERSIONS, indirect_contracts=())


@settings(max_examples=8)
@given(reverse=st.booleans())
def test_definition_order_is_recovered_canonically(reverse):
    definitions = (room(), sleep())
    stored = _stored(tuple(reversed(definitions)) if reverse else definitions)
    result = restage_layer4_archive(
        stored, candidate(), core_versions=VERSIONS, indirect_contracts=()
    )
    assert result.changed_resolver_ids == ()
    assert result.candidate.generation_fingerprint == stored.ref.definition_fingerprint


from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
