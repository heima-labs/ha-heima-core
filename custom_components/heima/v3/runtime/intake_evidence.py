"""Finite per-cycle availability inventory for a trusted fresh HA read."""

from dataclasses import dataclass
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.cycle_barrier import CycleInputBarrier
from ..contracts.payloads import freeze_persisted_projection


def _identifier(value: str, label: str) -> None:
    if type(value) is not str:
        raise TypeError(f"{label} must be a primitive string")
    if not value:
        raise ValueError(f"{label} must be nonempty")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True, init=False)
class CompleteIntakeEvidence:
    """One complete availability inventory, not proof of adapter freshness.

    The future HA adapter must create a collector from the active staged read
    bindings, supply one current-cycle result for each, and validate its source
    health from the same fresh read. This immutable value records only a bounded
    identity; it does not retain raw HA values or certify durable accounting.
    """

    barrier: CycleInputBarrier
    generation_id: str
    binding_count: int
    availability_fingerprint: str

    def __init__(self) -> None:
        raise TypeError("Complete intake evidence belongs to its collector")


class HAIntakeCollector:
    """One-shot exact membership check around one adapter-supplied HA read."""

    def __init__(
        self, *, cycle_id: int, generation_id: str, staged_binding_ids: tuple[str, ...]
    ) -> None:
        if type(cycle_id) is not int:
            raise TypeError("Intake cycle id must be a primitive integer")
        _identifier(generation_id, "Intake generation id")
        freeze_persisted_projection({"generation_id": generation_id})
        if type(staged_binding_ids) is not tuple:
            raise TypeError("Staged intake bindings require an immutable snapshot")
        expected: set[str] = set()
        for binding_id in staged_binding_ids:
            _identifier(binding_id, "Intake binding id")
            if binding_id in expected:
                raise ValueError("Staged intake binding occurs twice")
            expected.add(binding_id)
        self._cycle_id = cycle_id
        self._generation_id = generation_id
        self._expected = frozenset(expected)
        self._observed: dict[str, bool] = {}
        self._sealed = False

    def record(self, *, cycle_id: int, binding_id: str, available: bool) -> None:
        """Record an explicit current-cycle result; unavailable is still a result."""
        if self._sealed:
            raise RuntimeError("Intake collector is already sealed")
        if type(cycle_id) is not int:
            raise TypeError("Intake result cycle id must be a primitive integer")
        if cycle_id != self._cycle_id:
            raise ValueError("Intake result belongs to another cycle")
        _identifier(binding_id, "Intake binding id")
        if binding_id not in self._expected:
            raise ValueError("Intake result has no staged binding")
        if type(available) is not bool:
            raise TypeError("Intake availability must be boolean")
        if binding_id in self._observed:
            raise ValueError("Intake binding has two current-cycle results")
        self._observed[binding_id] = available

    def seal(
        self, barrier: CycleInputBarrier, *, source_health_valid: bool
    ) -> CompleteIntakeEvidence:
        """Consume the collector; a failed/incomplete read needs a new intake."""
        if self._sealed:
            raise RuntimeError("Intake collector is already sealed")
        self._sealed = True
        if type(barrier) is not CycleInputBarrier:
            raise TypeError("Complete intake requires a concrete input barrier")
        CycleInputBarrier.__post_init__(barrier)
        if barrier.cycle_id != self._cycle_id:
            raise ValueError("Intake barrier belongs to another cycle")
        if type(source_health_valid) is not bool:
            raise TypeError("Intake source health validity must be boolean")
        if not source_health_valid:
            raise ValueError("Intake source health is invalid")
        if self._observed.keys() != self._expected:
            raise ValueError("Intake lacks a result for every staged binding")
        material = (
            self._generation_id,
            barrier.cycle_id,
            barrier.when,
            barrier.max_append_ordinal,
            tuple(sorted(self._observed.items())),
        )
        fingerprint = sha256(canonical_json_bytes(material)).hexdigest()
        evidence = object.__new__(CompleteIntakeEvidence)
        object.__setattr__(evidence, "barrier", barrier)
        object.__setattr__(evidence, "generation_id", self._generation_id)
        object.__setattr__(evidence, "binding_count", len(self._expected))
        object.__setattr__(evidence, "availability_fingerprint", fingerprint)
        self._observed.clear()
        return evidence
