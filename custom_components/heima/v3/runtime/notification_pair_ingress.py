"""Off-cycle notification pair handoff to the ordinary event ingress."""

from collections.abc import Callable
from typing import Protocol

from .event_cycle_ingress import EventCycleIngress
from .state_acceptance import StateAcceptanceCoordinator, StateCycleContext


class NotificationPairIngress(Protocol):
    def admit_pending(
        self,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        ingress: Callable[[str], EventCycleIngress],
    ) -> None: ...

    def on_batch_committed(self, cycle_id: int) -> None: ...
