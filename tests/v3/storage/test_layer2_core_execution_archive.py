"""CA4-158 core producer signatures in the durable Layer-2 envelope."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.registry_definition_fingerprint import (
    canonical_registry_definition,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate

SNAPSHOT = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})


def _definitions(room_name="Living"):
    return RegistryDefinitions(
        (Room("living", "living", room_name, 0),),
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


def _candidate(room_name="Living"):
    return stage_test_registry_candidate(
        "g1",
        _definitions(room_name),
        SNAPSHOT,
        core_channel_bindings=(),
    )


def _stored():
    record = stage_layer2_registry_record(_candidate())
    return StoredLayerDefinition(record.ref, record.definition_bytes)


def _changed(stored, edit):
    value = json.loads(stored.definition_bytes)
    edit(value)
    encoded = canonical_json_bytes(value)
    return StoredLayerDefinition(
        replace(stored.ref, definition_fingerprint=sha256(encoded).hexdigest()), encoded
    )


def test_projection_archives_exact_core_producer_ids_and_restages():
    candidate = _candidate()
    archive = read_layer2_definition_archive(_stored())
    execution = json.loads(archive.resolved_execution_bytes)
    expected = {
        record.core_producer_id: record.signature.execution_fingerprint
        for record in candidate.core_household_records
    }
    assert execution["core_producers"] == expected
    assert len(expected) == 4
    assert all(len(digest) == 64 for digest in expected.values())
    resumed = restage_supported_layer2_archive(archive, SNAPSHOT, core_channel_bindings=())
    assert resumed.definition_bytes == candidate.definition_bytes


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda value: value["resolved_execution"].pop("core_producers"), "execution field"),
        (lambda value: value.update(resolved_execution=[]), "execution field"),
        (lambda value: value["resolved_execution"].update(core_producers=[]), "fingerprint map"),
        (
            lambda value: value["resolved_execution"]["core_producers"].update(
                {"layer2.household.guest_stay": "0"}
            ),
            "fingerprint map",
        ),
        (
            lambda value: value["resolved_execution"]["core_producers"].update({"": "0" * 64}),
            "fingerprint map",
        ),
    ],
)
def test_strict_core_execution_envelope_rejects_old_and_malformed_maps(edit, message):
    with pytest.raises(ValueError, match=message):
        read_layer2_definition_archive(_changed(_stored(), edit))


def test_valid_but_drifted_core_execution_blocks_restart():
    archive = read_layer2_definition_archive(_stored())
    execution = json.loads(archive.resolved_execution_bytes)
    execution["core_producers"]["layer2.household.guest_stay"] = "0" * 64
    altered = replace(archive, resolved_execution_bytes=canonical_json_bytes(execution))
    with pytest.raises(ValueError, match="differs from stored archive"):
        restage_supported_layer2_archive(altered, SNAPSHOT, core_channel_bindings=())


def test_projection_rejects_duplicate_staged_core_producer_id():
    candidate = _candidate()
    object.__setattr__(
        candidate,
        "core_household_records",
        (*candidate.core_household_records, candidate.core_household_records[0]),
    )
    with pytest.raises(ValueError, match="duplicated"):
        canonical_registry_definition(_definitions(), candidate)


@settings(max_examples=12, derandomize=True)
@given(st.text(alphabet="abc012", min_size=1, max_size=9))
def test_property_presentation_name_does_not_change_core_execution(name):
    candidate = _candidate(name)
    base = _candidate()
    assert candidate.core_household_records == base.core_household_records
    assert candidate.definition_fingerprint != base.definition_fingerprint or name == "Living"
