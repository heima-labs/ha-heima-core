"""Person and context declarations reload against fresh HA registry snapshots."""

import json
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.storage.decode_layer2_context import (
    decode_layer2_context_definitions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms


def _archive(keyword="guest"):
    person = Person("alex", "resident", "u1")
    source = DeclaredContextCalendarSource("household.guest_stay", ("calendar.guests",), (keyword,))
    defaults = GuestStayDefaults(("living",))
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (person,),
            (),
            (),
            (),
            (source,),
            defaults,
        ),
        RegistryHASnapshot(
            {},
            (HAPersonSource("alex", "person.alex", 0),),
            frozenset({"u1"}),
            frozenset({"calendar.guests"}),
            {},
        ),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    return archive, person, source, defaults


def test_context_archive_decodes_exact_typed_declarations_and_restages():
    archive, person, source, defaults = _archive()
    decoded = decode_layer2_context_definitions(archive)
    assert decoded.persons == (person,)
    assert decoded.calendar_sources == (source,)
    assert decoded.guest_stay_defaults == defaults
    stage_persons(decoded.persons, ha_person_ids=frozenset({"alex"}), ha_user_ids=frozenset({"u1"}))
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    stage_declared_context(
        decoded.calendar_sources,
        decoded.guest_stay_defaults,
        rooms=rooms,
        ha_calendar_ids=frozenset({"calendar.guests"}),
    )
    with pytest.raises(ValueError, match="HA person|Person"):
        stage_persons(decoded.persons, ha_person_ids=frozenset(), ha_user_ids=frozenset({"u1"}))
    with pytest.raises(ValueError, match="calendar"):
        stage_declared_context(
            decoded.calendar_sources,
            decoded.guest_stay_defaults,
            rooms=rooms,
            ha_calendar_ids=frozenset(),
        )


def _tamper(archive, edit):
    root = json.loads(archive.definitions_bytes)
    edit(root["$fields"])
    return replace(archive, definitions_bytes=canonical_json_bytes(root))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda fields: fields["persons"][0].update({"$type": "unknown"}), "unknown type"),
        (lambda fields: fields["persons"][0]["$fields"].pop("ha_user_id"), "field set"),
        (
            lambda fields: fields["declared_context_sources"][0]["$fields"].update(
                {"keywords": "guest"}
            ),
            "string array",
        ),
        (lambda fields: fields["guest_stay_defaults"].update({"$type": "unknown"}), "unknown type"),
    ],
)
def test_unknown_context_archive_shape_rejects(edit, error):
    archive, *_ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_context_definitions(_tamper(archive, edit))


def test_forged_context_archive_root_type_rejects():
    archive, *_ = _archive()
    root = json.loads(archive.definitions_bytes)
    root["$type"] = "unknown"
    with pytest.raises(ValueError, match="definition type"):
        decode_layer2_context_definitions(
            replace(archive, definitions_bytes=canonical_json_bytes(root))
        )


@given(st.text(alphabet="abc", min_size=1, max_size=10))
@settings(max_examples=15)
def test_property_calendar_keywords_survive_typed_archive_decode(keyword):
    archive, *_ = _archive(keyword)
    decoded = decode_layer2_context_definitions(archive)
    assert decoded.calendar_sources[0].keywords == (keyword,)
