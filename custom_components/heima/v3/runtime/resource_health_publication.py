"""Slow-path Layer-0 health publication to queue sizing and Layer 8."""

from collections.abc import Callable
from typing import Protocol

from ..contracts.runtime_resource_health import RuntimeHealthSnapshot
from .resource_health import RuntimeResourceHealthOwner
from .retry_queue_policy import RetryQueueBudget, retry_queue_budget


class ResourceBudgetPort(Protocol):
    def publish_budget(self, budget: RetryQueueBudget) -> None: ...


class RuntimeResourceHealthPublisher:
    """Publish one immutable reading to the owned slow-path consumers."""

    def __init__(
        self,
        owner: RuntimeResourceHealthOwner,
        pending: ResourceBudgetPort,
        project_health: Callable[[RuntimeHealthSnapshot], None],
    ) -> None:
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
        self._pending.publish_budget(budget)
        self._project_health(snapshot)
        return snapshot
