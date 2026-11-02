"""One closed HA light service call for a core-translated power target."""

from collections.abc import Mapping
from typing import Protocol

from ...runtime.routine_apply import HeimaCallCheck, RoutineApplyStep
from .control_context_ingress import HAControlContextIngress


class HALightServices(Protocol):
    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: Mapping[str, object],
        *,
        blocking: bool,
        return_response: bool,
        context: object = None,
    ) -> object: ...


class HALightApplyService:
    def __init__(self, services: HALightServices, control: HAControlContextIngress | None) -> None:
        if not callable(services.async_call):
            raise TypeError("HA light ApplyStep needs the service registry")
        self._services = services
        self._control = control

    async def apply(self, step: RoutineApplyStep) -> HeimaCallCheck:
        """Use the frozen core translation; the caller owns all admission fences.

        With control ingress the call runs under its own Heima context, and the
        result reports the CA4-171 self-check of a completed call.
        """
        service = "turn_on" if step.expected_power else "turn_off"
        data = {"entity_id": step.entity_id}
        if self._control is None:
            await self._services.async_call(
                "light", service, data, blocking=True, return_response=False
            )
            return "unchecked"
        context = self._control.mint_heima_context()
        try:
            await self._services.async_call(
                "light",
                service,
                data,
                blocking=True,
                return_response=False,
                context=context,
            )
        except BaseException:
            self._control.forget_heima_call(context.id)
            raise
        return self._control.check_heima_call(context.id)
