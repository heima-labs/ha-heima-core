"""Layer-2 count-only occurrence for one committed reconciliation."""

from dataclasses import dataclass
from typing import Literal

from .instants import EvidenceInstant, parse_instant

type ReconciliationChange = Literal["added", "removed", "changed", "held", "released"]


@dataclass(frozen=True, slots=True)
class ReconciliationChangeCount:
    object_kind: str
    change: ReconciliationChange
    room_id: str | None
    count: int

    def __post_init__(self) -> None:
        if not self.object_kind:
            raise ValueError("Reconciliation object kind is required")
        if self.change not in ("added", "removed", "changed", "held", "released"):
            raise ValueError("Unknown reconciliation change")
        if self.room_id == "":
            raise ValueError("Room id cannot be empty")
        if self.count < 1:
            raise ValueError("Reconciliation count must be positive")


@dataclass(frozen=True, slots=True)
class ConfigurationReconciliationOccurrence:
    operation_id: str
    composed_generation_id: str
    changes: tuple[ReconciliationChangeCount, ...]
    effective_at: EvidenceInstant

    def __post_init__(self) -> None:
        if not self.composed_generation_id:
            raise ValueError("Composed generation id is required")
        from hashlib import sha256

        expected = sha256(
            ("configuration.reconciled.operation.v1:" + self.composed_generation_id).encode()
        ).hexdigest()
        if self.operation_id != expected:
            raise ValueError("Reconciliation operation id does not match generation")
        if not self.changes:
            raise ValueError("Reconciliation needs changes")
        keys = tuple((item.object_kind, item.change, item.room_id or "") for item in self.changes)
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Reconciliation changes need canonical unique order")
        parse_instant(self.effective_at)
