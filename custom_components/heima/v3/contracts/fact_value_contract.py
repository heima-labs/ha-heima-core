"""CA4-153 staging-time value contract for one state claim."""

from dataclasses import dataclass
from typing import Literal

from .canonical_json import canonical_json_bytes

type FactValueKind = Literal["boolean", "categorical", "numeric", "structured"]


@dataclass(frozen=True, slots=True)
class FactValueContract:
    kind: FactValueKind
    vocabulary: tuple[str, ...] | None = None
    canonical_unit: str | None = None
    schema_id: str | None = None

    def __post_init__(self) -> None:
        if self.kind == "boolean":
            if any(
                value is not None
                for value in (self.vocabulary, self.canonical_unit, self.schema_id)
            ):
                raise ValueError("Boolean value contract has no vocabulary, unit or schema")
            return
        if self.kind == "categorical":
            vocabulary = self.vocabulary
            if (
                self.canonical_unit is not None
                or self.schema_id is not None
                or type(vocabulary) is not tuple
                or not vocabulary
            ):
                raise ValueError("Categorical value contract needs a closed nonempty vocabulary")
            if any(type(value) is not str for value in vocabulary):
                raise TypeError("Categorical vocabulary needs primitive strings")
            for value in vocabulary:
                canonical_json_bytes(value)
            if vocabulary != tuple(
                sorted(set(vocabulary), key=lambda value: value.encode("utf-16-be"))
            ):
                raise ValueError("Categorical vocabulary needs canonical unique order")
            return
        if self.kind == "numeric":
            if (
                self.vocabulary is not None
                or self.schema_id is not None
                or type(self.canonical_unit) is not str
                or not self.canonical_unit
            ):
                raise ValueError("Numeric value contract needs a canonical unit")
            canonical_json_bytes(self.canonical_unit)
            return
        if self.kind == "structured":
            if (
                self.vocabulary is not None
                or self.canonical_unit is not None
                or type(self.schema_id) is not str
                or not self.schema_id
            ):
                raise ValueError("Structured value contract needs only a nonempty schema id")
            canonical_json_bytes(self.schema_id)
            return
        raise ValueError("Unknown fact value contract kind")
