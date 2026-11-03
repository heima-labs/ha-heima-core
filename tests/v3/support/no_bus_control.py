"""Control ingress stand-in for HA cycle tests without a Home Assistant event bus."""

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from itertools import count
from types import SimpleNamespace

from custom_components.heima.v3.adapters.ha.control_context_ingress import (
    HAControlContextIngress,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.manual_origin_classifier import (
    EdgeContext,
    Power,
)
from custom_components.heima.v3.runtime.routine_apply import HeimaCallCheck


class NoBusControlIngress(HAControlContextIngress):
    """Preserve the old bus-free test boundary without claiming HA event proof."""

    def __init__(self) -> None:
        self._ids = count()

    @property
    def enabled(self) -> bool:
        return False

    @property
    def failure(self) -> tuple[str, EvidenceInstant] | None:
        return None

    def mint_heima_context(self) -> SimpleNamespace:
        return SimpleNamespace(id=f"no-bus-{next(self._ids)}")

    def check_heima_call(self, context_id: str) -> HeimaCallCheck:
        return "unchecked"

    def forget_heima_call(self, context_id: str) -> None:
        pass

    def is_heima_context(self, context_id: object) -> bool:
        return False

    def configure_entities(
        self,
        entity_ids: frozenset[str],
        request_cycle: Callable[[], None] | None = None,
    ) -> None:
        pass

    async def resolve_actors(self, hass: object, persons: object) -> None:
        pass

    def edge_evidence(self, context: object, entity_id: str, edge_at: float):
        return EdgeContext(False, "no_user", None), ()

    def consume(self, call_id: int, entity_id: str) -> None:
        pass

    def consume_matching_heima(
        self, context_id: object, entity_id: str, power: Power, edge_at: float
    ) -> None:
        pass


def call_service_event(
    context: object,
    data: Mapping[str, object] | None = None,
    time_fired: datetime | None = None,
) -> SimpleNamespace:
    """An HA `call_service` Event: core always sets context, data and time_fired."""
    return SimpleNamespace(
        context=context,
        data={} if data is None else data,
        time_fired=datetime.now(UTC) if time_fired is None else time_fired,
    )
