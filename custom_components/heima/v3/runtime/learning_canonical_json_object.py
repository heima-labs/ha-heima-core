"""Bounded canonical JSON objects for Layer-3 typed parameters."""

from collections.abc import Mapping
from math import copysign, isfinite
from types import MappingProxyType
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes

_MAX_SAFE_INTEGER = 2**53 - 1
_MAX_SIZE = 16 * 1024


def _freeze(value: object, depth: int, ancestors: set[int]) -> object:
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        if not -_MAX_SAFE_INTEGER <= value <= _MAX_SAFE_INTEGER:
            raise ValueError("Canonical JSON integer exceeds safe range")
        return value
    if type(value) is float:
        if not isfinite(value) or (value == 0 and copysign(1.0, value) < 0):
            raise ValueError("Canonical JSON float must be finite and not negative zero")
        return value
    if type(value) not in (dict, MappingProxyType, list, tuple):
        raise ValueError("Canonical JSON object has an unsupported value")
    if depth > 8:
        raise ValueError("Canonical JSON object exceeds nesting depth eight")
    identity = id(value)
    if identity in ancestors:
        raise ValueError("Canonical JSON object is cyclic")
    ancestors.add(identity)
    try:
        if type(value) in (dict, MappingProxyType):
            mapping = cast(Mapping[object, object], value)
            if any(type(key) is not str for key in mapping):
                raise ValueError("Canonical JSON object keys must be text")
            return MappingProxyType(
                {
                    cast(str, key): _freeze(item, depth + 1, ancestors)
                    for key, item in mapping.items()
                }
            )
        return tuple(
            _freeze(item, depth + 1, ancestors)
            for item in cast(list[object] | tuple[object, ...], value)
        )
    finally:
        ancestors.remove(identity)


def validate_canonical_json_object(value: object) -> Mapping[str, object]:
    """Copy an RFC-8785 JSON object into bounded, deeply immutable values.

    A text decoder must reject duplicate names before constructing its mapping;
    duplicates cannot be recovered from an already parsed Python dict.
    """
    if type(value) not in (dict, MappingProxyType):
        raise TypeError("Canonical JSON root must be an object")
    frozen = cast(Mapping[str, object], _freeze(value, 1, set()))
    if len(canonical_json_bytes(frozen)) > _MAX_SIZE:
        raise ValueError("Canonical JSON object exceeds 16 KiB")
    return frozen
