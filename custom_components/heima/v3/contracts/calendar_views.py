"""Bounded, immutable Layer-0 calendar view declarations."""

from dataclasses import dataclass
from re import fullmatch

from .canonical_json import canonical_json_bytes
from .timing import Window


@dataclass(frozen=True, slots=True)
class CalendarViewRequirement:
    requirement_id: str
    entity_id: str
    upcoming_horizon: Window

    def __post_init__(self) -> None:
        if not self.requirement_id:
            raise ValueError("Calendar view needs a nonempty requirement id")
        canonical_json_bytes(self.requirement_id)
        if fullmatch("calendar\\.[a-z0-9_]+", self.entity_id) is None:
            raise ValueError("Calendar view needs one canonical calendar entity")
        Window.__post_init__(self.upcoming_horizon)
