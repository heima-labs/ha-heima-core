"""Per-run health transition tracker; no persistence, consumer I/O or DAG access."""

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.runtime_health import (
    RuntimeErrorCause,
    RuntimeHealthOccurrence,
    RuntimeHealthPhase,
    build_runtime_health_occurrence,
    runtime_health_operation_id,
)


class RuntimeHealthTracker:
    """Serialized host supplies fresh run identity and both authoritative causes.

    Bootstrap calls observe once. Repeated state emits nothing. A consumer retries
    the original immutable occurrence, never reconstructs it with a new time.
    Only the latest occurrence is retained here; there is no delivery journal.
    """

    def __init__(self, run_id: str) -> None:
        runtime_health_operation_id(run_id, 1)
        self._run_id = run_id
        self._sequence = 0
        self._causes: tuple[RuntimeErrorCause, ...] = ()
        self._last: RuntimeHealthOccurrence | None = None

    @property
    def last_occurrence(self) -> RuntimeHealthOccurrence | None:
        """Same immutable object for exact retry; not a new emitted transition."""
        return self._last

    @property
    def causes(self) -> tuple[RuntimeErrorCause, ...]:
        return self._causes

    def observe(
        self,
        *,
        no_active_manifest: bool,
        persistence_write_failing: bool,
        detected_at: EvidenceInstant,
    ) -> RuntimeHealthOccurrence | None:
        if type(no_active_manifest) is not bool:
            raise TypeError("Manifest cause requires an explicit boolean")
        if type(persistence_write_failing) is not bool:
            raise TypeError("Persistence cause requires an explicit boolean")
        parse_instant(detected_at)
        causes: list[RuntimeErrorCause] = []
        if no_active_manifest:
            causes.append("no_active_manifest")
        if persistence_write_failing:
            causes.append("persistence_write_failing")
        current = tuple(causes)
        if current == self._causes:
            return None
        phase: RuntimeHealthPhase
        if not current:
            phase = "restored"
        elif not self._causes:
            phase = "error_opened"
        else:
            phase = "causes_changed"
        sequence = self._sequence + 1
        occurrence = build_runtime_health_occurrence(
            self._run_id, sequence, phase, current if current else self._causes, detected_at
        )
        self._sequence = sequence
        self._causes = current
        self._last = occurrence
        return occurrence
