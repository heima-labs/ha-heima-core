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
        if type(self.requirement_id) is not str or not self.requirement_id:
            raise ValueError("Calendar view needs a nonempty requirement id")
        canonical_json_bytes(self.requirement_id)
        if (
            type(self.entity_id) is not str
            or fullmatch(r"calendar\.[a-z0-9_]+", self.entity_id) is None
        ):
            raise ValueError("Calendar view needs one canonical calendar entity")
        if type(self.upcoming_horizon) is not Window:
            raise TypeError("Calendar view needs a positive bounded horizon")
        Window.__post_init__(self.upcoming_horizon)
