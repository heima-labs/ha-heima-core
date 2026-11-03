"""Process-scoped HA `call_service` ingress for control-origin proof (Layer 0 §5.1.1).

Every Heima `ApplyCall` runs under its own fresh HA `Context`. The ingress records
those context ids for positive exclusion and checks that each completed call was
observed as its own `call_service` event (CA4-171 condition 5). A missing event
disables manual-control ingress for the process (CA4-173); a new process starts
enabled. Only context ids, never HA payloads or user identities, are retained.
"""

from collections.abc import Callable
from importlib import import_module
from typing import Any, Protocol

from ...contracts.instants import EvidenceInstant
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
        self._unsubscribe = hass.bus.async_listen(
            "call_service", ha_core.callback(self.on_call_service)
        )

    def close(self) -> None:
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def on_call_service(self, event: Any) -> None:
        """O(1): mark a Heima call as observed; other calls are ignored here."""
        context_id = getattr(getattr(event, "context", None), "id", None)
        if type(context_id) is str and context_id in self._awaiting:
            self._awaiting[context_id] = True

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
