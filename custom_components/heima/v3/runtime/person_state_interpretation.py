"""Core interpretation of an HA person's current state."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.payloads import PreparedPayload, freeze_house_fact_value

_HOME = freeze_house_fact_value(True)
_AWAY = freeze_house_fact_value(False)


@dataclass(frozen=True, slots=True)
class PersonStateResult:
    available: bool
    value: PreparedPayload | None
    diagnostic: Literal["invalid_raw_type"] | None = None


@dataclass(frozen=True, slots=True)
class PersonStateInterpretation:
    """Only the core person producer may use this open-zone state mapping."""

    def decode(self, raw: object) -> PersonStateResult:
        if type(raw) is not str:
            return PersonStateResult(False, None, "invalid_raw_type")
        if raw in ("unknown", "unavailable"):
            return PersonStateResult(False, None)
        return PersonStateResult(True, _HOME if raw == "home" else _AWAY)
