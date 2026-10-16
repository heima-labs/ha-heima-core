"""A completed-cycle marker shape; construction never proves a durable commit."""

from dataclasses import dataclass

from .instants import EvidenceInstant, parse_instant
from .payloads import PreparedPayload, freeze_persisted_projection


@dataclass(frozen=True, slots=True)
class CycleCommitMarker:
    cycle_id: int
    completed_at: EvidenceInstant

    def __post_init__(self) -> None:
        if type(self.cycle_id) is not int:
            raise TypeError("Cycle marker id requires a primitive integer")
        parse_instant(self.completed_at)
        self.projection()

    def projection(self) -> PreparedPayload:
        return freeze_persisted_projection(
            {"cycle_id": self.cycle_id, "completed_at": self.completed_at}
        )
