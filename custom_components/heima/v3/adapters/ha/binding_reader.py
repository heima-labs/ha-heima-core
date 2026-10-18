"""Read one staged Sensor from HA's in-memory state or calendar view."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from ...runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)


class HAStateView(Protocol):
    @property
    def state(self) -> str: ...

    @property
    def attributes(self) -> Mapping[str, object]: ...


class HAStateRegistry(Protocol):
    def get(self, entity_id: str) -> HAStateView | None: ...


@dataclass(frozen=True, slots=True)
class RawBindingInput:
    """Transient wrapper: None can itself be a present HA attribute value."""

    value: object


type InterpretSensorInput = Callable[[StagedSensorRead, object], bool]
type CalendarActiveNow = Callable[[str], RawBindingInput | None]
type CheckStateSource = Callable[[StagedSensorRead, HAStateView], bool]


class HABindingReader:
    """Small synchronous adapter for one current-cycle read per Sensor.

    Calendar extraction must come from Layer 0's ready pre-DAG active_now view.
    The interpretation port belongs to the staged Layer-2 Sensor definition.
    Neither port may fetch from a provider or reuse a previous-cycle result.
    """

    def __init__(
        self,
        states: HAStateRegistry,
        interpret: InterpretSensorInput,
        *,
        calendar_active_now: CalendarActiveNow | None = None,
        check_state_source: CheckStateSource | None = None,
    ) -> None:
        if not callable(states.get):
            raise TypeError("HA state registry requires an in-memory get operation")
        if not callable(interpret):
            raise TypeError("HA binding reader requires an interpretation port")
        if calendar_active_now is not None and not callable(calendar_active_now):
            raise TypeError("Calendar active_now port must be callable")
        if check_state_source is not None and not callable(check_state_source):
            raise TypeError("HA source check port must be callable")
        self._states = states
        self._interpret = interpret
        self._calendar_active_now = calendar_active_now
        self._check_state_source = check_state_source

    def read_sensor(self, sensor: StagedSensorRead) -> bool:
        if type(sensor) is not StagedSensorRead:
            raise TypeError("HA reader requires a staged Sensor read")
        sensor.__post_init__()
        binding = sensor.binding
        raw: RawBindingInput | None
        if type(binding) is CalendarWindowReadBinding:
            calendar = self._calendar_active_now
            if calendar is None:
                raise RuntimeError("Calendar active_now extraction is unavailable")
            raw = calendar(binding.entity_id)
        else:
            state = self._states.get(binding.entity_id)
            if state is None:
                return False
            if type(state.state) is not str:
                raise TypeError("HA State.state must be a string")
            if state.state in ("unknown", "unavailable"):
                return False
            if self._check_state_source is not None:
                source_ok = self._check_state_source(sensor, state)
                if type(source_ok) is not bool:
                    raise TypeError("HA source check must return a boolean")
                if not source_ok:
                    return False
            if type(binding) is StateReadBinding:
                raw = RawBindingInput(state.state)
            elif type(binding) is AttributeReadBinding:
                if binding.attribute not in state.attributes:
                    return False
                raw = RawBindingInput(state.attributes[binding.attribute])
            else:
                raise TypeError("HA reader requires a known binding shape")
        if raw is None:
            return False
        if type(raw) is not RawBindingInput:
            raise TypeError("Calendar extraction requires a raw input wrapper")
        available = self._interpret(sensor, raw.value)
        if type(available) is not bool:
            raise TypeError("Sensor interpretation availability must be boolean")
        return available
