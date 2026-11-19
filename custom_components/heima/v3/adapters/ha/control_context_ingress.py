"""Process-scoped HA `call_service` ingress for control-origin proof (Layer 0 §5.1.1).

Every Heima `ApplyCall` runs under its own fresh HA `Context`. The ingress records
those context ids for positive exclusion and checks that each completed call was
observed as its own `call_service` event (CA4-171 condition 5). A missing event
disables manual-control ingress for the process (CA4-173); a new process starts
enabled. Only context ids, never HA payloads or user identities, are retained.
"""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import replace
from importlib import import_module
from types import MappingProxyType
from typing import Any, Protocol, cast

from ...contracts.fact_sources import UserActor
from ...contracts.instants import EvidenceInstant
from ...runtime.manual_origin_classifier import ActorClass, CallFact, EdgeContext, Power
from ...runtime.person_staging import StagedPersonInventory
from ...runtime.routine_apply import HeimaCallCheck

# CA4-173: Heima context ids live as long as the longest CA4-172 window (120 s).
HEIMA_CONTEXT_RETENTION_SECONDS = 120.0


class _Loop(Protocol):
    def time(self) -> float: ...


class HAControlContextIngress:
    """One instance per HA process; it outlives active-cycle owner replacement."""

    def __init__(
        self,
        loop: _Loop,
        new_context: Callable[[], Any],
    ) -> None:
        self._loop = loop
        self._new_context = new_context
        # Insertion order is mint order, so expiry pops from the front in O(1) amortized.
        self._heima: dict[str, float] = {}
        self._awaiting: dict[str, bool] = {}
        self._enabled = True
        self._failure: tuple[str, EvidenceInstant] | None = None
        self._unsubscribe: Callable[[], None] | None = None
        self._states: Any = None
        self._entities: frozenset[str] = frozenset()
        self._request_cycle: Callable[[], None] | None = None
        self._first_calls: dict[str, int] = {}
        self._calls: dict[int, CallFact] = {}
        self._call_order: deque[int] = deque()
        self._pending_users: dict[int, str] = {}
        self._queues: dict[str, deque[int]] = {}
        self._next_call_id = 0

    @classmethod
    def for_hass(cls, hass: Any) -> "HAControlContextIngress":
        ha_core = import_module("homeassistant.core")
        return cls(hass.loop, ha_core.Context)

    @property
    def enabled(self) -> bool:
        """False after a failed self-check; manual and physical origins then stay unknown."""
        return self._enabled

    @property
    def failure(self) -> tuple[str, EvidenceInstant] | None:
        """First failed self-check, retained across active-cycle owner replacement."""
        return self._failure

    def note_failure(self, apply_step_id: str, when: EvidenceInstant) -> None:
        if self._failure is None:
            self._failure = (apply_step_id, when)

    def start(self, hass: Any) -> None:
        ha_core = import_module("homeassistant.core")
        self._states = hass.states

        # HA runs a listener on the event loop only when the function itself is marked as a
        # callback; a bound method cannot be marked and a partial is unwrapped to it.
        @ha_core.callback
        def on_call_service(event: Any) -> None:
            self.on_call_service(event)

        self._unsubscribe = hass.bus.async_listen("call_service", on_call_service)

    def close(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def on_call_service(self, event: Any) -> None:
        """Capture bounded call facts at the HA event boundary."""
        # HA core gives every Event a Context, data and time_fired; a call_service event
        # fired by another integration can still carry a malformed payload.
        context = event.context
        context_id = context.id
        if context_id in self._awaiting:
            self._awaiting[context_id] = True
        data = event.data
        fired_at = event.time_fired.timestamp()
        self._expire_calls(fired_at)
        domain = data.get("domain")
        service = data.get("service")
        service_data = data.get("service_data")
        if type(domain) is not str or type(service) is not str:
            return
        targets = self._explicit_targets(service_data)
        heima = context_id in self._heima
        first = not heima and context_id not in self._first_calls
        if not first and not targets:
            return  # rules 2 and 3 read only first calls and registered-target calls
        self._next_call_id += 1
        call_id = self._next_call_id
        user_id = context.user_id
        actor_class: ActorClass = "no_user" if user_id is None else "system_user"
        call = CallFact(
            call_id,
            context_id,
            fired_at,
            domain,
            service,
            targets,
            context.parent_id is not None,
            first,
            actor_class,
            None,
            MappingProxyType({}),
            heima=heima,
        )
        self._calls[call_id] = call
        self._call_order.append(call_id)
        if first:
            self._first_calls[context_id] = call_id
        if type(user_id) is str and targets and not heima:
            self._pending_users[call_id] = user_id
        if targets and self._request_cycle is not None:
            self._request_cycle()
        if domain not in ("light", "switch", "homeassistant") or service not in (
            "turn_on",
            "turn_off",
            "toggle",
        ):
            return
        expected_powers: dict[str, Power | None] = {}
        for entity_id in sorted(targets):
            queue = self._queue_for(entity_id)
            if queue:
                previous = self._calls[queue[-1]].expected_powers[entity_id]
            else:
                state = self._states.get(entity_id)
                previous = None if state is None else state.state
            # Explicit targets exist only in a Mapping payload.
            expected = self._expected_power(
                entity_id, service, previous, cast(Mapping[str, object], service_data)
            )
            if expected is not None and expected == previous:
                continue
            expected_powers[entity_id] = expected
            queue.append(call_id)
        self._calls[call_id] = replace(
            self._calls[call_id], expected_powers=MappingProxyType(expected_powers)
        )

    def configure_entities(
        self,
        entity_ids: frozenset[str],
        request_cycle: Callable[[], None] | None = None,
    ) -> None:
        """Bind call memory to the active registered Actuator entities."""
        self._entities = entity_ids
        self._request_cycle = request_cycle
        self._queues = {
            entity_id: queue for entity_id, queue in self._queues.items() if entity_id in entity_ids
        }

    def _explicit_targets(self, service_data: object) -> frozenset[str]:
        if not isinstance(service_data, Mapping):
            return frozenset()
        raw = service_data.get("entity_id")
        values = (raw,) if type(raw) is str else raw if isinstance(raw, list) else ()
        return frozenset(
            value for value in values if type(value) is str and value in self._entities
        )

    @staticmethod
    def _expected_power(
        entity_id: str, service: str, previous: object, data: Mapping[str, object]
    ) -> Power | None:
        if previous not in ("on", "off"):
            return None
        if service == "turn_off" or (service == "toggle" and previous == "on"):
            return "off"
        # CA4-174: HA core turns a light off at zero brightness, including via homeassistant.
        if entity_id.startswith("light.") and (
            data.get("brightness") == 0 or data.get("brightness_pct") == 0
        ):
            return "off"
        return "on"

    def _expire_calls(self, now: float) -> None:
        while self._call_order:
            call_id = self._call_order[0]
            call = self._calls[call_id]
            if now - call.fired_at <= HEIMA_CONTEXT_RETENTION_SECONDS:
                break
            self._call_order.popleft()
            del self._calls[call_id]
            self._pending_users.pop(call_id, None)
            if self._first_calls.get(call.context_id) == call_id:
                del self._first_calls[call.context_id]

    def _queue_for(self, entity_id: str) -> deque[int]:
        queue = self._queues.setdefault(entity_id, deque())
        while queue and queue[0] not in self._calls:
            queue.popleft()
        return queue

    async def resolve_actors(self, hass: Any, persons: StagedPersonInventory) -> None:
        """Resolve temporary HA identities before the next Actuator read cycle."""
        pending = self._pending_users
        self._pending_users = {}
        for call_id, user_id in pending.items():
            user = await hass.auth.async_get_user(user_id)
            # A missing or system-generated user keeps the capture-time "system_user" class.
            if call_id not in self._calls or user is None or user.system_generated:
                continue
            person = persons.by_user_id.get(user_id)
            role = "none" if person is None else person.household_role
            self._calls[call_id] = replace(
                self._calls[call_id],
                actor_class="user",
                user_actor=UserActor(role, user.is_admin),
            )

    def edge_evidence(
        self, context: Any, entity_id: str, edge_at: float
    ) -> tuple[EdgeContext, tuple[CallFact, ...]]:
        self._expire_calls(edge_at)
        context_id = getattr(context, "id", None)
        first_id = self._first_calls.get(context_id) if type(context_id) is str else None
        first = self._calls[first_id] if first_id is not None else None
        user_id = getattr(context, "user_id", None)
        edge_context = EdgeContext(
            getattr(context, "parent_id", None) is not None,
            "no_user" if user_id is None else "user",
            first,
        )
        return edge_context, tuple(self._calls[item] for item in self._queue_for(entity_id))

    def consume(self, call_id: int, entity_id: str, power: Power) -> None:
        """Consume the explaining call; under rule 2 that is its context's queued call."""
        call = self._calls.get(call_id)
        if call is None:
            return
        self._calls[call_id] = replace(call, consumed_entities=call.consumed_entities | {entity_id})
        queue = self._queues.get(entity_id)
        if queue is None:
            return
        queued = (
            call_id
            if call_id in queue
            else next(
                (
                    item
                    for item in queue
                    if self._calls[item].context_id == call.context_id
                    and self._calls[item].expected_powers[entity_id] == power
                ),
                None,
            )
        )
        if queued is not None:
            queue.remove(queued)
            if not queue:
                del self._queues[entity_id]

    def consume_matching_heima(
        self, context_id: object, entity_id: str, power: Power, edge_at: float
    ) -> None:
        """A rule-1 confirmation consumes the matching Heima queue entry."""
        _, pending = self.edge_evidence(None, entity_id, edge_at)
        consistent = tuple(
            call
            for call in pending
            if call.heima
            and call.expected_powers[entity_id] == power
            and call.fired_at <= edge_at  # edge_evidence already expired calls past 120 s
        )
        matching_context = next(
            (call for call in consistent if call.context_id == context_id), None
        )
        claimed = matching_context or (consistent[0] if consistent else None)
        if claimed is not None:
            self.consume(claimed.call_id, entity_id, power)

    def mint_heima_context(self) -> Any:
        """A fresh context with no user and no parent for one Heima ApplyCall."""
        now = self._loop.time()
        self._expire(now)
        context = self._new_context()
        self._heima[context.id] = now
        self._awaiting[context.id] = False
        return context

    def check_heima_call(self, context_id: str) -> HeimaCallCheck:
        """After a completed call: was it seen? `not_observed` is returned once per process."""
        observed = self._awaiting.pop(context_id)
        if observed or not self._enabled:
            return "observed" if observed else "unchecked"
        self._enabled = False
        return "not_observed"

    def forget_heima_call(self, context_id: str) -> None:
        """A call that raised proves nothing about the event; drop its pending check."""
        del self._awaiting[context_id]

    def is_heima_context(self, context_id: object) -> bool:
        if type(context_id) is not str:
            return False
        self._expire(self._loop.time())
        return context_id in self._heima

    def _expire(self, now: float) -> None:
        while self._heima:
            oldest, minted = next(iter(self._heima.items()))
            if now - minted <= HEIMA_CONTEXT_RETENTION_SECONDS:
                return
            del self._heima[oldest]
