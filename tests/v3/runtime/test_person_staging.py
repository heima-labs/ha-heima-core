"""Person roles are staged from committed declarations and HA registry ids."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.person_staging import Person, stage_persons


def _stage(*persons, ha_person_ids=frozenset({"p1", "p2"}), ha_user_ids=frozenset({"u1", "u2"})):
    return stage_persons(tuple(persons), ha_person_ids=ha_person_ids, ha_user_ids=ha_user_ids)


def test_classifications_are_frozen_and_unclassified_ha_people_are_ignored():
    resident = Person("p1", "resident", "u1")
    staged = _stage(resident, ha_person_ids=frozenset({"p1", "p2", "p3"}))
    assert staged.by_person_id == {"p1": resident}
    assert staged.by_user_id == {"u1": resident}
    assert "p2" not in staged.by_person_id
    with pytest.raises(TypeError):
        staged.by_person_id["p2"] = Person("p2", "guest", None)
    assert len(staged.semantic_fingerprints["p1"]) == 64
    with pytest.raises(TypeError):
        staged.semantic_fingerprints["p1"] = "altered"


def test_person_semantic_fingerprint_changes_only_with_committed_identity_fields():
    original = _stage(Person("p1", "resident", "u1")).semantic_fingerprints["p1"]
    assert (
        _stage(
            Person("p1", "resident", "u1"), ha_person_ids=frozenset({"p1", "p2", "p3"})
        ).semantic_fingerprints["p1"]
        == original
    )
    assert _stage(Person("p1", "guest", "u1")).semantic_fingerprints["p1"] != original
    assert _stage(Person("p1", "resident", "u2")).semantic_fingerprints["p1"] != original
    assert _stage(Person("p1", "resident", None)).semantic_fingerprints["p1"] != original


@pytest.mark.parametrize(
    ("persons", "message"),
    [
        ((Person("p1", "resident", None), Person("p1", "guest", None)), "Duplicate HA person"),
        ((Person("p1", "resident", "u1"), Person("p2", "guest", "u1")), "Duplicate HA user"),
        ((Person("missing", "guest", None),), "absent from the HA person"),
        ((Person("p1", "resident", "missing"),), "absent from the HA user"),
    ],
)
def test_rejects_duplicate_and_absent_ha_references(persons, message):
    with pytest.raises(ValueError, match=message):
        _stage(*persons)


@pytest.mark.parametrize("field", ["ha_person_id", "ha_user_id"])
def test_rejects_empty_ha_identifiers(field):
    values = {"ha_person_id": "p1", "household_role": "resident", "ha_user_id": "u1"}
    values[field] = ""
    with pytest.raises(ValueError, match="nonempty"):
        Person(**values)
    with pytest.raises(ValueError, match="role"):
        Person("p1", "administrator", None)


@settings(max_examples=15)
@given(st.sets(st.text(alphabet="abc", min_size=1, max_size=3), max_size=5))
def test_property_classification_only_contains_declared_ha_person_ids(ids):
    ordered = sorted(ids)
    persons = tuple(Person(person_id, "guest", None) for person_id in ordered)
    staged = stage_persons(persons, ha_person_ids=frozenset(ids), ha_user_ids=frozenset())
    assert frozenset(staged.by_person_id) == frozenset(ids)
    assert staged.by_user_id == {}
    assert frozenset(staged.semantic_fingerprints) == frozenset(ids)
