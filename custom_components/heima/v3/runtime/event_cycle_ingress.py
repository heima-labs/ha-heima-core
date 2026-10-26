"""Guard and forward one event on a coordinator's active cycle thread."""

from collections.abc import Callable

from ..contracts.house_facts import HouseFact
from .event_buffer import EventOccurrenceBuffer
from .event_claim_admission import EventClaimAdmission
from .history_view_requirement_staging import EventBufferStream
from .pending_facts import PreparedPendingFact, prepare_pending_fact
from .state_acceptance import StateAcceptanceCoordinator, StateCycleContext


class EventCycleIngress:
    """Bind exact event claims, shared order, buffer and loss-free handoff.

    A trusted producer adapter builds the fact and supplies its owner id.
    Source/actor shape and event-family deduplication remain the adapter's
    responsibility. A forwarding failure blocks this port; the coordinator
    must record the corresponding observation gap and recover separately.
    """

    def __init__(
        self,
        *,
        cycle: StateCycleContext,
        coordinator: StateAcceptanceCoordinator,
        claims: EventClaimAdmission,
        buffer: EventOccurrenceBuffer,
        producer_id: str,
        deliver: Callable[[PreparedPendingFact], None],
        on_forwarding_failure: Callable[[EventBufferStream], None] | None = None,
    ) -> None:
        if (
            type(cycle) is not StateCycleContext
            or type(coordinator) is not StateAcceptanceCoordinator
        ):
            raise TypeError("Event ingress needs an active coordinator cycle")
        if type(claims) is not EventClaimAdmission or type(buffer) is not EventOccurrenceBuffer:
            raise TypeError("Event ingress needs a claim gate and event buffer")
        if claims.composition is not cycle.generation.composition:
            raise ValueError("Event ingress claim inventory differs from cycle generation")
        if type(producer_id) is not str or not producer_id:
            raise ValueError("Event ingress needs a nonempty producer owner id")
        if not callable(deliver):
            raise TypeError("Event ingress needs an ordered delivery owner")
        if on_forwarding_failure is not None and not callable(on_forwarding_failure):
            raise TypeError("Event ingress failure reporter must be callable")
        self._cycle = cycle
        self._coordinator = coordinator
        self._claims = claims
        self._buffer = buffer
        self._producer_id = producer_id
        self._deliver = deliver
        self._on_forwarding_failure = on_forwarding_failure
        self._blocked = False

    def require_active(self) -> None:
        """Fence even a producer-owned duplicate retry to the active cycle."""
        if self._blocked:
            raise RuntimeError("Event ingress is blocked after forwarding failure")
        self._coordinator.require_current_cycle(self._cycle)

    def admit(self, fact: HouseFact) -> bool:
        """Return False for a diagnosed undeclared claim; no order is consumed."""
        self.require_active()
        if type(fact) is not HouseFact:
            raise TypeError("Event ingress needs an immutable HouseFact")
        if fact.when != self._cycle.when:
            raise ValueError("Event fact must use its cycle instant")
        if not self._claims.check(
            fact_type=fact.fact_type,
            where=fact.where,
            producer_id=self._producer_id,
            when=fact.when,
        ):
            return False
        try:
            stream = EventBufferStream(fact.fact_type, fact.where)
            self._buffer.effective_horizon(stream)
            order = self._coordinator.allocate_order(self._cycle)
            prepared = prepare_pending_fact(fact, order, "event")
            self._buffer.append(prepared)
            self._deliver(prepared)
        except Exception:
            self._blocked = True
            if self._on_forwarding_failure is not None:
                self._on_forwarding_failure(EventBufferStream(fact.fact_type, fact.where))
            raise
        return True
