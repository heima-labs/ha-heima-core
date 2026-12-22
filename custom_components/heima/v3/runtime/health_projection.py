"""Read-only Layer-8 health projection from Layer-0 owner changes."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4

from ..contracts.instants import EvidenceInstant
from ..contracts.runtime_health import DegradationCode, RuntimeHealthConsumer
from .persistence_health import DurableWriteOutcome, PersistenceHealth
from .runtime_health import RuntimeHealthTracker


class HealthProjection:
    """Rebuild once at start, then react only to typed owner changes."""

    def __init__(self, consumer: RuntimeHealthConsumer | None = None) -> None:
        self.persistence = PersistenceHealth(())
        self.runtime = RuntimeHealthTracker(uuid4().hex)
        self.state: str | None = None
        self._manifest_active = False
        self._restage_mismatch = False
        self._degradations: set[DegradationCode] = set()
        self._listeners: set[Callable[[], None]] = set()
        self._consumer = consumer

    def listen(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(listener)
        listener()
        return lambda: self._listeners.discard(listener)

    def rebuild(
        self,
        *,
        manifest_active: bool,
        restage_mismatch: bool = False,
    ) -> None:
        """Degradation codes follow only their owner events (L0 §9); rebuild keeps them."""
        self._manifest_active = manifest_active
        self._restage_mismatch = restage_mismatch
        self._refresh()

    def set_manifest_active(self, active: bool) -> None:
        self._manifest_active = active
        self._refresh()

    def activate_manifest(self, *, restage_mismatch: bool) -> None:
        self._manifest_active = True
        self._restage_mismatch = restage_mismatch
        self._refresh()

    def record_write_outcome(self, outcome: DurableWriteOutcome) -> None:
        self.persistence.install_kind(outcome.kind)
        self.persistence.record(outcome)
        self._refresh()

    def release_failed_composition(self) -> None:
        """The reconciliation owner has finished retained failed work."""
        self.persistence.release_failed_work("composed_generation")
        self._refresh()

    def set_degradation(self, code: DegradationCode, active: bool) -> None:
        if active:
            self._degradations.add(code)
        else:
            self._degradations.discard(code)
        self._refresh()

    @property
    def degradation_codes(self) -> tuple[DegradationCode, ...]:
        """Current degradation codes in stable order."""
        return tuple(sorted(self._degradations))

    def _refresh(self) -> None:
        occurrence = self.runtime.observe(
            no_active_manifest=not self._manifest_active,
            persistence_write_failing=self.persistence.write_failing,
            stored_composition_restage_mismatch=self._restage_mismatch,
            detected_at=EvidenceInstant(datetime.now(UTC).isoformat(timespec="microseconds")),
        )
        if occurrence is not None and self._consumer is not None:
            self._consumer.on_runtime_health(occurrence)
        state = "error" if self.runtime.causes else "degraded" if self._degradations else "ok"
        if state == self.state:
            return
        self.state = state
        for listener in tuple(self._listeners):
            listener()
