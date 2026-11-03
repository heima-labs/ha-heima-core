"""Control ingress stand-in for HA cycle tests without a Home Assistant event bus."""

from itertools import count
from types import SimpleNamespace

from custom_components.heima.v3.adapters.ha.control_context_ingress import (
    HAControlContextIngress,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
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
