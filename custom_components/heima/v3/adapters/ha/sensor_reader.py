"""Current-cycle in-memory HA extraction for one staged Layer-2 Sensor."""

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol

from ...contracts.instants import EvidenceInstant
from ...contracts.location import Location
from ...runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StateReadBinding,
)
from ...runtime.sensor_assessment import AssessedSensorReading, assess_sensor_reading
from ...runtime.sensor_staging import SensorDefinition
from .binding_reader import CalendarActiveNow, RawBindingInput


class HAReportedState(Protocol):
    @property
    def state(self) -> str: ...

    @property
    def attributes(self) -> Mapping[str, object]: ...

    @property
    def last_reported(self) -> datetime: ...


class HAReportedStates(Protocol):
    def get(self, entity_id: str) -> HAReportedState | None: ...


class HASensorReader:
    """Read a bound HA path once and hand only transient data to Layer 2."""

    def __init__(
        self,
        states: HAReportedStates,
        *,
        calendar_active_now: CalendarActiveNow | None = None,
    ) -> None:
        if not callable(states.get):
            raise TypeError("Sensor reader requires an in-memory HA state registry")
        if calendar_active_now is not None and not callable(calendar_active_now):
            raise TypeError("Calendar active_now port must be callable")
        self._states = states
        self._calendar_active_now = calendar_active_now

    def assess(
        self, sensor: SensorDefinition, observed_at: EvidenceInstant
    ) -> AssessedSensorReading:
        """No cache, external fetch, source authority or durable admission."""
        if type(sensor) is not SensorDefinition:
            raise TypeError("HA Sensor reader requires a staged Sensor")
        sensor.__post_init__()
        binding = sensor.sensor_input.read.binding
        raw: object = None
        present = False
        last_reported: datetime | None = None
        live_unit: object = None
        live_device_class: object = None
        live_state_class: object = None
        if type(binding) is CalendarWindowReadBinding:
            calendar = self._calendar_active_now
            if calendar is None:
                raise RuntimeError("Calendar active_now extraction is unavailable")
            extracted = calendar(binding.entity_id)
            if extracted is not None:
                if type(extracted) is not RawBindingInput:
                    raise TypeError("Calendar extraction requires a raw input wrapper")
                raw = extracted.value
                present = True
        else:
            state = self._states.get(binding.entity_id)
            if state is not None:
                current = state.state
                if type(current) is not str:
                    raise TypeError("HA State.state must be a string")
                attributes = state.attributes
                if not isinstance(attributes, Mapping):
                    raise TypeError("HA State.attributes must be a mapping")
                if current not in ("unknown", "unavailable"):
                    if type(binding) is StateReadBinding:
                        raw, present = current, True
                    elif type(binding) is AttributeReadBinding:
                        if binding.attribute in attributes:
                            raw, present = attributes[binding.attribute], True
                    else:
                        raise TypeError("Sensor reader requires a known binding shape")
                    if present:
                        last_reported = state.last_reported
                        live_unit = attributes.get("unit_of_measurement")
                        live_device_class = attributes.get("device_class")
                        live_state_class = attributes.get("state_class")
        return assess_sensor_reading(
            sensor,
            raw_available=present,
            raw=raw,
            observed_at=observed_at,
            last_reported=last_reported,
            live_unit=live_unit,
            live_device_class=live_device_class,
            live_state_class=live_state_class,
        )

    def assess_solar_pair(
        self,
        elevation: SensorDefinition,
        azimuth: SensorDefinition,
        observed_at: EvidenceInstant,
    ) -> tuple[AssessedSensorReading, AssessedSensorReading]:
        """Evaluate both core solar attributes from one captured HA State."""
        expected = (
            (elevation, "solar_elevation", "elevation"),
            (azimuth, "solar_azimuth", "azimuth"),
        )
        for sensor, sensor_id, attribute in expected:
            if type(sensor) is not SensorDefinition:
                raise TypeError("Solar pair needs core Sensor definitions")
            sensor.__post_init__()
            binding = sensor.sensor_input.read.binding
            if (
                sensor.sensor_id != sensor_id
                or sensor.fact_type != f"external.solar_{attribute}"
                or sensor.where != Location("casa")
                or type(binding) is not AttributeReadBinding
                or binding.entity_id != "sun.sun"
                or binding.attribute != attribute
            ):
                raise ValueError("Solar pair needs the two reserved Sun attribute paths")
        state = self._states.get("sun.sun")
        if state is None:
            current: str | None = None
            attributes: Mapping[str, object] = {}
            last_reported = None
        else:
            current = state.state
            if type(current) is not str:
                raise TypeError("HA State.state must be a string")
            source_attributes = state.attributes
            if not isinstance(source_attributes, Mapping):
                raise TypeError("HA State.attributes must be a mapping")
            attributes = dict(source_attributes)
            last_reported = state.last_reported
        readings = tuple(
            assess_sensor_reading(
                sensor,
                raw_available=current not in (None, "unknown", "unavailable")
                and attribute in attributes,
                raw=attributes.get(attribute),
                observed_at=observed_at,
                last_reported=last_reported,
                live_unit=attributes.get("unit_of_measurement"),
                live_device_class=attributes.get("device_class"),
                live_state_class=attributes.get("state_class"),
            )
            for sensor, _, attribute in expected
        )
        return readings[0], readings[1]
