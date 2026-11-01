"""One closed HA light service call for a core-translated power target."""

from collections.abc import Mapping
from typing import Protocol

from ...runtime.routine_apply import RoutineApplyStep


class HALightServices(Protocol):
    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: Mapping[str, object],
        *,
        blocking: bool,
        return_response: bool,
    ) -> object: ...


class HALightApplyService:
    def __init__(self, services: HALightServices) -> None:
        if not callable(services.async_call):
            raise TypeError("HA light ApplyStep needs the service registry")
        self._services = services

    async def apply(self, step: RoutineApplyStep) -> None:
        """Use the frozen core translation; the caller owns all admission fences."""
        await self._services.async_call(
            "light",
            "turn_on" if step.expected_power else "turn_off",
            {"entity_id": step.entity_id},
            blocking=True,
            return_response=False,
        )
