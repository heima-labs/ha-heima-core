"""Stored Layer-2 definitions are admitted only with their known archive shape."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.storage.decode_layer2_inventory import _decode_derivation_exclusions
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate


def _stored(name="Living"):
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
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
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    return StoredLayerDefinition(record.ref, record.definition_bytes)


def _changed(stored, edit):
    value = json.loads(stored.definition_bytes)
    edit(value)
    encoded = canonical_json_bytes(value)
    return StoredLayerDefinition(
        replace(stored.ref, definition_fingerprint=sha256(encoded).hexdigest()), encoded
    )


@pytest.mark.parametrize(
    ("shape", "valid"),
    [
        ("complete", True),
        ("not_dict", False),
        ("missing_required", False),
        ("unknown_field", False),
    ],
)
def test_definition_field_set_mcdc(shape, valid):
    def edit(value):
        fields = value["definitions"]["$fields"]
        if shape == "not_dict":
            value["definitions"]["$fields"] = []
        elif shape == "missing_required":
            del fields["rooms"]
        elif shape == "unknown_field":
            fields["unknown"] = None

    stored = _changed(_stored(), edit)
    if valid:
        read_layer2_definition_archive(stored)
    else:
        with pytest.raises(ValueError, match="unknown definition field set"):
            read_layer2_definition_archive(stored)


def test_valid_archive_returns_canonical_immutable_sections():
    stored = _stored()
    archive = read_layer2_definition_archive(stored)
    assert archive.ref == stored.ref
    definitions = json.loads(archive.definitions_bytes)
    assert definitions["$fields"]["rooms"][0]["$fields"]["display_name"] == "Living"
    execution = json.loads(archive.resolved_execution_bytes)
    assert set(execution) == {"actuators", "fusions", "persons", "sensors", "core_producers"}
    assert all(execution[name] == {} for name in ("actuators", "fusions", "persons", "sensors"))
    assert set(execution["core_producers"]) == {
        "layer2.household.guest_stay",
        "layer2.household.planned_absence",
        "layer2.presence_household.untracked",
        "layer2.casa_occupancy.no_input",
    }
    assert archive.definitions_bytes != archive.resolved_execution_bytes


def _exclusion(source, source_id):
    root = "custom_components.heima.v3.runtime.ha_inventory_snapshot."
    return {
        "$type": root + "DerivationExclusion",
        "$fields": {
            "key": {
                "$type": root + "DerivationKey",
                "$fields": {"source": source, "source_id": source_id},
            }
        },
    }


def test_legacy_archive_has_no_exclusions():
    assert _decode_derivation_exclusions({}) == ()


@pytest.mark.parametrize(
    "source,source_id", [("unknown", "x"), ("ha_area", ""), (7, "x"), ("ha_area", 7)]
)
def test_exclusion_archive_rejects_invalid_key(source, source_id):
    with pytest.raises(ValueError, match="Unknown derivation exclusion key"):
        _decode_derivation_exclusions({"derivation_exclusions": [_exclusion(source, source_id)]})


def test_archive_rejects_non_array_exclusions():
    stored = _changed(
        _stored(), lambda value: value["definitions"]["$fields"].update(derivation_exclusions={})
    )
    with pytest.raises(ValueError, match="derivation exclusions must be an array"):
        read_layer2_definition_archive(stored)


def test_archive_accepts_every_known_optional_field_together():
    stored = _changed(
        _stored(),
        lambda value: value["definitions"]["$fields"].update(
            generated_stability={"$map": []},
            person_sources=[],
            actuator_defaults=None,
        ),
    )
    read_layer2_definition_archive(stored)


@pytest.mark.parametrize("answers", [None, {}])
def test_archive_rejects_non_array_derivation_answers(answers):
    stored = _changed(
        _stored(),
        lambda value: value["definitions"]["$fields"].update(derivation_answers=answers),
    )
    with pytest.raises(ValueError, match="derivation answers must be an array"):
        read_layer2_definition_archive(stored)


def test_person_source_archive_field_is_optional_and_unknown_fields_reject():
    empty = _stored()
    assert "person_sources" not in json.loads(empty.definition_bytes)["definitions"]["$fields"]
    read_layer2_definition_archive(empty)
    candidate = stage_test_registry_candidate(
        "layer2-person",
        RegistryDefinitions(
            (), (), (), (), (Person("p1", "resident", None),), (), (), (), (), GuestStayDefaults(())
        ),
        RegistryHASnapshot(
            {}, (HAPersonSource("p1", "person.p1", 1),), frozenset(), frozenset(), {}
        ),
        core_channel_bindings=(),
    )
    stored = stage_layer2_registry_record(candidate)
    read_layer2_definition_archive(StoredLayerDefinition(stored.ref, stored.definition_bytes))
    assert len(json.loads(stored.definition_bytes)["definitions"]["$fields"]["person_sources"]) == 1
    with pytest.raises(ValueError, match="unknown definition field set"):
        read_layer2_definition_archive(
            _changed(
                StoredLayerDefinition(stored.ref, stored.definition_bytes),
                lambda value: value["definitions"]["$fields"].update({"unexpected": []}),
            )
        )


def test_nonempty_sensor_definition_retains_resolved_fingerprint_map():
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        Location("room", room_id="living"),
        "lab.status",
    )
    base = _stored()
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            (sensor,),
            (),
            (),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    execution = json.loads(archive.resolved_execution_bytes)
    assert execution["sensors"] == dict(candidate.sensors.semantic_fingerprints)
    assert execution["sensors"]["status"]
    assert archive.ref != base.ref


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda value: value.update(extra=True), "top-level"),
        (lambda value: value["definitions"].update({"$type": "unknown"}), "definition type"),
        (lambda value: value["definitions"]["$fields"].pop("sensors"), "definition field"),
        (lambda value: value["definitions"]["$fields"].update({"rooms": {}}), "inventory"),
        (lambda value: value["resolved_execution"].pop("fusions"), "execution field"),
        (
            lambda value: value["resolved_execution"]["sensors"].update({"s": "invalid"}),
            "fingerprint map",
        ),
    ],
)
def test_unknown_archive_shapes_reject_even_with_matching_digest(edit, error):
    with pytest.raises(ValueError, match=error):
        read_layer2_definition_archive(_changed(_stored(), edit))


def test_wrong_layer_digest_and_noncanonical_bytes_reject():
    stored = _stored()
    with pytest.raises(ValueError, match="Layer-2 reference"):
        read_layer2_definition_archive(replace(stored, ref=replace(stored.ref, layer="layer3")))
    with pytest.raises(ValueError, match="fingerprint differs"):
        read_layer2_definition_archive(
            replace(stored, ref=replace(stored.ref, definition_fingerprint="0" * 64))
        )
    with pytest.raises(ValueError, match="canonical JSON"):
        read_layer2_definition_archive(replace(stored, definition_bytes=b'{ "a": 1 }'))


@given(st.text(alphabet="abc", min_size=1, max_size=10))
@settings(max_examples=15)
def test_property_valid_room_names_round_trip_through_archive_envelope(name):
    stored = _stored(name)
    archive = read_layer2_definition_archive(stored)
    assert (
        json.loads(archive.definitions_bytes)["$fields"]["rooms"][0]["$fields"]["display_name"]
        == name
    )
