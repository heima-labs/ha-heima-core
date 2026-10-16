"""Immutable intake append boundary, never a full-cycle or source-health proof."""

from dataclasses import dataclass

from .instants import EvidenceInstant, parse_instant
from .payloads import PreparedPayload, freeze_persisted_projection


@dataclass(frozen=True, slots=True)
class CycleInputBarrier:
    cycle_id: int
    when: EvidenceInstant
    max_append_ordinal: int

    def __post_init__(self) -> None:
        if type(self.cycle_id) is not int:
            raise TypeError("Intake cycle id requires a primitive integer")
        if type(self.max_append_ordinal) is not int:
            raise TypeError("Intake ordinal requires a primitive integer")
        if self.max_append_ordinal < 0:
            raise ValueError("Intake ordinal cannot be negative")
        parse_instant(self.when)
        self.projection()

    def projection(self) -> PreparedPayload:
        return freeze_persisted_projection(
            {
                "cycle_id": self.cycle_id,
                "when": self.when,
                "max_append_ordinal": self.max_append_ordinal,
            }
        )
