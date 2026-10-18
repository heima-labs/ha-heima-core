"""Staged exact-string Layer-2 interpretation with an explicit no-default sentinel."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import PreparedPayload, freeze_house_fact_value


@dataclass(frozen=True, slots=True)
class NoDefault:
    pass


NO_DEFAULT = NoDefault()


@dataclass(frozen=True, slots=True)
class MappingReadResult:
    available: bool
    value: PreparedPayload | None
    diagnostic: Literal["invalid_raw_type"] | None


@dataclass(frozen=True, slots=True, init=False)
class MappingInterpretation:
    """Detached static values; runtime reads only an immutable exact lookup."""

    mapping: Mapping[str, PreparedPayload]
    default: PreparedPayload | NoDefault

    def __init__(self) -> None:
        raise TypeError("Stage a mapping interpretation before evaluation")

    def decode(self, raw: object) -> MappingReadResult:
        if type(raw) is not str:
            return MappingReadResult(False, None, "invalid_raw_type")
        if raw in self.mapping:
            return MappingReadResult(True, self.mapping[raw], None)
        fallback = self.default
        if fallback is NO_DEFAULT:
            return MappingReadResult(False, None, None)
        if type(fallback) is not PreparedPayload:
            raise RuntimeError("Staged mapping default is invalid")
        return MappingReadResult(True, fallback, None)


def stage_mapping_interpretation(
    mapping: dict[str, object], *, default: object = NO_DEFAULT
) -> MappingInterpretation:
    """Validate every possible static fact value before generation cutover."""
    if type(mapping) is not dict:
        raise TypeError("Mapping interpretation requires a dictionary")
    prepared: dict[str, PreparedPayload] = {}
    for raw, value in mapping.items():
        if type(raw) is not str:
            raise TypeError("Mapping input key must be a primitive string")
        canonical_json_bytes(raw)
        prepared[raw] = freeze_house_fact_value(value)
    if default is NO_DEFAULT:
        prepared_default: PreparedPayload | NoDefault = NO_DEFAULT
    else:
        if type(default) is NoDefault:
            raise TypeError("Mapping no-default must be the singleton sentinel")
        prepared_default = freeze_house_fact_value(default)
    result = object.__new__(MappingInterpretation)
    object.__setattr__(result, "mapping", MappingProxyType(prepared))
    object.__setattr__(result, "default", prepared_default)
    return result
