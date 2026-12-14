"""Layer-5 editable definitions carry the complete `Location` field object (L8 §6.2, CA4-193)."""

import copy

import pytest

from custom_components.heima.v3.runtime.layer5_definition_json import (
    decode_layer5_definition,
    encode_layer5_definition,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure

ROOM = {"scope": "room", "room_id": "cucina", "zone_id": None, "room_ids": None}
CASA = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
ZONE = {"scope": "zone", "room_id": None, "zone_id": "giorno", "room_ids": None}


def _profile(subject=ROOM, where=CASA):
    return {
        "guard_profile_id": "cucina_vacanza",
        "subject": copy.deepcopy(subject),
        "bindings": [
            {
                "capability": {"capability_id": "occupancy", "version": "1"},
                "canonical_binding": {"fact_type": "occupancy", "where": copy.deepcopy(where)},
            }
        ],
    }


def _reaction(trigger_where=ROOM):
    return {
        "reaction_id": "cucina_on",
        "reaction_descriptor_id": "routine.actuation_bundle",
        "reaction_descriptor_version": "1",
        "relation_profile": None,
        "subject": copy.deepcopy(ROOM),
        "canonical_descriptor_configuration": {
            "trigger": {
                "kind": "state_transition",
                "fact_type": "occupancy",
                "where": copy.deepcopy(trigger_where),
                "from_value": "absent",
                "to_value": "present",
            },
            "canonical_envelope": {"axes": [], "supported_cells": []},
            "bundle": [],
            "guard_profile_id": "cucina_vacanza",
            "timing_path_id": None,
            "maximum_delay_seconds": None,
        },
        "display_name": None,
        "group_label": None,
    }


def test_profile_decodes_to_archive_form_without_mutating_the_payload():
    payload = _profile(where=ZONE)
    before = copy.deepcopy(payload)
    archived = decode_layer5_definition("guard_profile", payload, "cucina_vacanza")
    assert payload == before
    assert archived["subject"] == {"scope": "room", "room_id": "cucina"}
    assert archived["bindings"][0]["where"] == {"scope": "zone", "zone_id": "giorno"}


def test_reaction_subject_and_trigger_where_decode_to_archive_form():
    archived = decode_layer5_definition("reaction", _reaction(), "cucina_on")
    assert archived["subject"] == {"scope": "room", "room_id": "cucina"}
    assert archived["trigger"]["where"] == {"scope": "room", "room_id": "cucina"}


@pytest.mark.parametrize(
    ("field", "value", "code", "path"),
    [
        ("reaction_id", "other", "conflict", "/reaction_id"),
        ("relation_profile", "other", "unsupported", "/relation_profile"),
    ],
)
def test_reaction_decode_validates_by_default(field, value, code, path):
    payload = _reaction()
    payload[field] = value
    with pytest.raises(StagingFailure) as caught:
        decode_layer5_definition("reaction", payload, "cucina_on")
    assert (caught.value.code, caught.value.field_path) == (code, path)


def test_encode_returns_the_complete_location_field_object():
    profile = encode_layer5_definition(
        "guard_profile",
        {
            "guard_profile_id": "cucina_vacanza",
            "definition": {
                "subject": {"scope": "room", "room_id": "cucina"},
                "bindings": [
                    {
                        "capability_id": "occupancy",
                        "version": "1",
                        "fact_type": "occupancy",
                        "where": {"scope": "zone", "zone_id": "giorno"},
                    }
                ],
            },
        },
    )
    assert profile == _profile(where=ZONE)


@pytest.mark.parametrize(
    ("where", "code", "path"),
    [
        ({"scope": "casa", "room_id": None}, "required", "/room_ids"),
        ({**CASA, "extra": 1}, "invalid_value", "/extra"),
        ({**ROOM, "room_ids": ["cucina"]}, "unsupported", "/room_ids"),
        ({**ZONE, "room_id": "cucina"}, "invalid_value", "/room_id"),
        ({**ROOM, "zone_id": "giorno"}, "invalid_value", "/zone_id"),
    ],
)
def test_incomplete_or_mixed_location_is_rejected_at_its_field(where, code, path):
    with pytest.raises(StagingFailure) as caught:
        decode_layer5_definition("guard_profile", _profile(where=where), "cucina_vacanza")
    prefix = "/bindings/0/canonical_binding/where"
    assert (caught.value.code, caught.value.field_path) == (code, prefix + path)


def test_incomplete_subject_and_trigger_are_rejected_at_their_field():
    with pytest.raises(StagingFailure) as caught:
        decode_layer5_definition(
            "guard_profile",
            _profile(subject={"scope": "room", "room_id": "cucina"}),
            "cucina_vacanza",
        )
    assert caught.value.field_path == "/subject/room_ids"
    with pytest.raises(StagingFailure) as caught:
        decode_layer5_definition(
            "reaction", _reaction({"scope": "room", "room_id": "cucina"}), "cucina_on"
        )
    assert caught.value.field_path == "/canonical_descriptor_configuration/trigger/where/room_ids"
