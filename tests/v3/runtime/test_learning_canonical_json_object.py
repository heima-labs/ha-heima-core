"""Bounded immutable JSON object boundary for Layer-3 typed parameters."""

from dataclasses import dataclass
from math import inf, nan
from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.learning_canonical_json_object import (
    validate_canonical_json_object,
)


def test_copies_nested_objects_and_preserves_array_and_unicode_order():
    supplied = {"z": [{"😀": "e\u0301", "\ue000": [2, None]}], "a": True}
    frozen = validate_canonical_json_object(supplied)
    supplied["z"][0]["😀"] = "changed"
    assert frozen["z"][0]["😀"] == "e\u0301"
    assert frozen["z"][0]["\ue000"] == (2, None)
    with pytest.raises(TypeError):
        frozen["z"][0]["😀"] = "changed"
    assert list(frozen) == ["z", "a"]


@pytest.mark.parametrize("bad", [None, [], (), "x", 1, True, MappingProxyType({1: "bad"})])
def test_rejects_non_object_root_or_nontext_key(bad):
    with pytest.raises((TypeError, ValueError)):
        validate_canonical_json_object(bad)


@dataclass(frozen=True)
class _Record:
    value: int


@pytest.mark.parametrize(
    "bad",
    [
        {"x": nan},
        {"x": inf},
        {"x": -inf},
        {"x": -0.0},
        {"x": 2**53},
        {"x": -(2**53)},
        {"x": b"x"},
        {"x": _Record(1)},
        {"x": lambda: 1},
        {"x": "\ud800"},
    ],
)
def test_rejects_noncanonical_or_unsupported_values(bad):
    with pytest.raises((TypeError, ValueError)):
        validate_canonical_json_object(bad)


def test_depth_and_size_boundaries():
    allowed = {}
    current = allowed
    for _ in range(7):
        child = {}
        current["x"] = child
        current = child
    current["value"] = 1
    validate_canonical_json_object(allowed)
    too_deep = {"x": allowed}
    with pytest.raises(ValueError, match="depth"):
        validate_canonical_json_object(too_deep)
    validate_canonical_json_object({"x": "a" * (16 * 1024 - 8)})
    with pytest.raises(ValueError, match="16 KiB"):
        validate_canonical_json_object({"x": "a" * (16 * 1024)})


def test_cycle_rejected_and_shared_child_allowed():
    child = {"value": 1}
    assert validate_canonical_json_object({"a": child, "b": child})["b"]["value"] == 1
    cyclic = {}
    cyclic["self"] = cyclic
    with pytest.raises(ValueError, match="cyclic"):
        validate_canonical_json_object(cyclic)


@settings(max_examples=35)
@given(st.lists(st.integers(min_value=-(2**53 - 1), max_value=2**53 - 1), max_size=12))
def test_property_array_order_is_preserved(values):
    frozen = validate_canonical_json_object({"array": values})
    assert frozen["array"] == tuple(values)
