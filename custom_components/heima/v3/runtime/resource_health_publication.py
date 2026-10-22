"""Slow-path Layer-0 health publication to queue sizing and Layer 8."""

from collections.abc import Callable

from ..contracts.runtime_resource_health import RuntimeHealthSnapshot
from .pending_facts import BoundedPendingFacts
from .resource_health import RuntimeResourceHealthOwner
from .retry_queue_policy import retry_queue_budget


class RuntimeResourceHealthPublisher:
    """Publish one immutable reading to the owned slow-path consumers."""

    def __init__(
        self,
        owner: RuntimeResourceHealthOwner,
        pending: BoundedPendingFacts,
        project_health: Callable[[RuntimeHealthSnapshot], None],
    ) -> None:
        if type(owner) is not RuntimeResourceHealthOwner:
            raise TypeError("Resource publication needs its health owner")
        if type(pending) is not BoundedPendingFacts:
            raise TypeError("Resource publication needs its pending queue")
        if not callable(project_health):
            raise TypeError("Resource publication needs the Layer-8 projection port")
        self._owner = owner
        self._pending = pending
        self._project_health = project_health

    def publish(self, captured_monotonic_ns: int) -> RuntimeHealthSnapshot:
        """Recompute capacity from the latest known enforceable limit only here."""
        snapshot = self._owner.publish(captured_monotonic_ns)
        probe = snapshot.probe
        memory_limit = probe.enforceable_memory_limit_bytes if probe is not None else None
        budget = retry_queue_budget(memory_limit)
        self._pending.publish_capacity(budget.capacity_bytes)
        self._project_health(snapshot)
        return snapshot
