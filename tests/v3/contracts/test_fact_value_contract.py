"""CA4-153 claim contracts reject impossible staging shapes."""

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract


def test_four_valid_contract_kinds_are_distinct_and_immutable():
    boolean = FactValueContract("boolean")
    categorical = FactValueContract("categorical", ("absent", "present"))
    numeric = FactValueContract("numeric", canonical_unit="°C")
    structured = FactValueContract("structured", schema_id="household.guest_stay.v1")
    assert len({boolean, categorical, numeric, structured}) == 4
    assert structured != FactValueContract("structured", schema_id="household.planned_absence.v1")
    assert FactValueContract("numeric", canonical_unit="1") != numeric
    with pytest.raises(FrozenInstanceError):
        numeric.canonical_unit = "%"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"kind": "boolean", "vocabulary": ("false", "true")},
        {"kind": "boolean", "canonical_unit": "1"},
        {"kind": "categorical", "vocabulary": ("a",), "canonical_unit": "1"},
        {"kind": "categorical", "vocabulary": ()},
        {"kind": "categorical", "vocabulary": ("a", "a")},
        {"kind": "categorical", "vocabulary": ("b", "a")},
        {"kind": "numeric"},
        {"kind": "numeric", "canonical_unit": ""},
        {"kind": "numeric", "vocabulary": ("a",), "canonical_unit": "1"},
        {"kind": "structured"},
        {"kind": "structured", "schema_id": ""},
        {"kind": "structured", "schema_id": "household.guest_stay.v1", "canonical_unit": "1"},
        {"kind": "boolean", "schema_id": "household.guest_stay.v1"},
        {"kind": "categorical", "vocabulary": ("a",), "schema_id": "x"},
        {"kind": "numeric", "canonical_unit": "1", "schema_id": "x"},
    ],
)
def test_invalid_contract_shape_rejects(kwargs):
    with pytest.raises((TypeError, ValueError)):
        FactValueContract(**kwargs)


@given(st.sets(st.text(alphabet="abc", min_size=0, max_size=5), min_size=1, max_size=8))
@settings(max_examples=30)
def test_property_categorical_vocabulary_has_unique_canonical_order(values):
    canonical = tuple(sorted(values, key=lambda value: value.encode("utf-16-be")))
    assert FactValueContract("categorical", canonical).vocabulary == canonical
