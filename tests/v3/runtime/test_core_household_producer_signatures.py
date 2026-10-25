"""CA4-158 core producer signatures follow staged semantic inputs only."""

from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_household_producer_signatures import (
    CoreHouseholdProducerRecord,
    core_household_producer_records,
    core_household_producer_signatures,
)
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
    stage_declared_context,
)
from custom_components.heima.v3.runtime.person_producers import (
    HAPersonSource,
    derive_person_producers,
)
from custom_components.heima.v3.runtime.person_staging import Person, stage_persons
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms

HOUSE = Location("casa")
GUEST = ("household.guest_stay", HOUSE)
ABSENCE = ("household.planned_absence", HOUSE)
PRESENCE = ("presence.household", HOUSE)


def _staged(
    *,
    guest_keywords=("Guests",),
    absence_keywords=("Holiday",),
    guest_rooms=("living",),
    guest_source=True,
    absence_source=True,
):
    rooms = stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})
    sources = []
    ids = set()
    if guest_source:
        sources.append(
            DeclaredContextCalendarSource(
                "household.guest_stay", ("calendar.guests",), guest_keywords
            )
        )
        ids.add("calendar.guests")
    if absence_source:
        sources.append(
            DeclaredContextCalendarSource(
                "household.planned_absence", ("calendar.absence",), absence_keywords
            )
        )
        ids.add("calendar.absence")
    return stage_declared_context(
        tuple(sources),
        GuestStayDefaults(guest_rooms),
        rooms=rooms,
        ha_calendar_ids=frozenset(ids),
    )


def _people(*, tracked=False, untracked=False):
    persons = (Person("p1", "resident", None),) if tracked or untracked else ()
    inventory = stage_persons(
        persons,
        ha_person_ids=frozenset({"p1"} if persons else ()),
        ha_user_ids=frozenset(),
    )
    sources = (HAPersonSource("p1", "person.p1", 1 if tracked else 0),) if persons else ()
    return derive_person_producers(inventory, sources)


def _signatures(staged=None, people=None):
    return core_household_producer_signatures(
        _staged() if staged is None else staged,
        _people() if people is None else people,
    )


def test_exact_contract_projection_for_no_sources_and_untracked_presence():
    staged = _staged(guest_source=False, absence_source=False)
    signatures = _signatures(staged)
    records = core_household_producer_records(staged, _people())
    assert set(signatures) == {GUEST, ABSENCE, PRESENCE}
    assert tuple((record.core_producer_id, record.claim) for record in records) == (
        ("layer2.household.guest_stay", GUEST),
        ("layer2.household.planned_absence", ABSENCE),
        ("layer2.presence_household.untracked", PRESENCE),
    )
    assert signatures[GUEST].value_contract.schema_id == "household.guest_stay.v1"
    assert signatures[ABSENCE].value_contract.schema_id == "household.planned_absence.v1"
    assert signatures[PRESENCE].value_contract.kind == "boolean"
    expected = sha256(
        canonical_json_bytes(
            [
                "layer2.presence_household.untracked",
                "1",
                None,
                {"tracked_ha_person_ids": []},
            ]
        )
    ).hexdigest()
    assert signatures[PRESENCE].execution_fingerprint == expected
    assert (
        signatures[GUEST].execution_fingerprint
        == sha256(
            canonical_json_bytes(
                [
                    "layer2.household.guest_stay",
                    "1",
                    "household.guest_stay.v1",
                    {
                        "calendar_entity_ids": [],
                        "keywords": [],
                        "guest_room_ids": ["living"],
                    },
                ]
            )
        ).hexdigest()
    )
    assert (
        signatures[ABSENCE].execution_fingerprint
        == sha256(
            canonical_json_bytes(
                [
                    "layer2.household.planned_absence",
                    "1",
                    "household.planned_absence.v1",
                    {"calendar_entity_ids": [], "keywords": []},
                ]
            )
        ).hexdigest()
    )


def test_core_record_requires_staged_fingerprint_construction():
    record = core_household_producer_records(_staged(), _people())[0]
    with pytest.raises(TypeError, match="Stage a core household producer"):
        CoreHouseholdProducerRecord("invented", record.claim, record.signature)


def test_declared_projections_include_only_own_normalized_configuration():
    baseline = _signatures()
    guest = _signatures(_staged(guest_keywords=("Guests", "Family")))
    absence = _signatures(_staged(absence_keywords=("Holiday", "Travel")))
    rooms = _signatures(_staged(guest_rooms=()))
    assert guest[GUEST] != baseline[GUEST]
    assert guest[ABSENCE] == baseline[ABSENCE]
    assert absence[ABSENCE] != baseline[ABSENCE]
    assert absence[GUEST] == baseline[GUEST]
    assert rooms[GUEST] != baseline[GUEST]
    assert rooms[ABSENCE] == baseline[ABSENCE]
    assert all(candidate[PRESENCE] == baseline[PRESENCE] for candidate in (guest, absence, rooms))


def test_normalized_keyword_order_case_and_duplicate_do_not_change_signature():
    base = _signatures(_staged(absence_keywords=("HOLIDAY", "Travel")))
    equivalent = _signatures(_staged(absence_keywords=(" travel ", "holiday", "HOLIDAY")))
    assert equivalent[ABSENCE] == base[ABSENCE]


def test_untracked_resident_list_is_diagnostic_only_but_tracked_uses_fusion():
    baseline = _signatures()
    untracked = _signatures(people=_people(untracked=True))
    tracked = _signatures(people=_people(tracked=True))
    assert untracked[PRESENCE] == baseline[PRESENCE]
    assert PRESENCE not in tracked
    assert set(tracked) == {GUEST, ABSENCE}


@pytest.mark.parametrize("invalid", [None, {}, "invalid"])
def test_requires_staged_inputs(invalid):
    with pytest.raises(TypeError):
        core_household_producer_signatures(invalid, _people())
    with pytest.raises(TypeError):
        core_household_producer_signatures(_staged(), invalid)


@given(word=st.text(alphabet="ABCabc ", min_size=1, max_size=15).filter(str.strip))
@settings(max_examples=30, deadline=None)
def test_property_keyword_normalization_equivalence(word):
    lower = _signatures(_staged(guest_keywords=(word,)))[GUEST]
    upper = _signatures(_staged(guest_keywords=(word.swapcase(),)))[GUEST]
    assert lower == upper
