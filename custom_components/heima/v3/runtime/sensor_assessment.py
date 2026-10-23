"""Pure Layer-2 availability assessment after an in-memory HA binding read."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.payloads import PreparedPayload
from .sensor_staging import SensorDefinition

type SensorDiagnostic = Literal[
    "source_age_invalid",
    "source_unit_drift",
    "device_class_drift",
    "state_class_drift",
    "numeric_out_of_bounds",
    "invalid_raw_type",
    "invalid_calendar_input",
    "invalid_numeric_input",
    "invalid_converted_number",
]


@dataclass(frozen=True, slots=True)
class AssessedSensorReading:
    available: bool
    value: object
    confidence: float | None
    diagnostics: tuple[SensorDiagnostic, ...]


def assess_sensor_reading(
    sensor: SensorDefinition,
    *,
    raw_available: bool,
    raw: object,
    observed_at: EvidenceInstant,
    last_reported: datetime | None,
    live_unit: object,
    live_device_class: object,
    live_state_class: object,
) -> AssessedSensorReading:
    """Apply declared availability gates without inventing a fresh device report."""
    if type(sensor) is not SensorDefinition:
        raise TypeError("Sensor assessment requires a staged definition")
    if type(raw_available) is not bool:
        raise TypeError("Binding availability must be boolean")
    now = parse_instant(observed_at)
    if not raw_available:
        return AssessedSensorReading(False, None, None, ())
    diagnostics: list[SensorDiagnostic] = []
    if sensor.expected_device_class is not None and live_device_class is not None:
        if live_device_class != sensor.expected_device_class:
            diagnostics.append("device_class_drift")
    if sensor.expected_state_class is not None and live_state_class is not None:
        if live_state_class != sensor.expected_state_class:
            diagnostics.append("state_class_drift")
    if sensor.max_source_age is not None:
        if (
            type(last_reported) is not datetime
            or last_reported.utcoffset() is None
            or not 0 <= (now - last_reported).total_seconds() <= sensor.max_source_age.seconds
        ):
            diagnostics.append("source_age_invalid")
            return AssessedSensorReading(False, None, None, tuple(diagnostics))
    if not sensor.sensor_input.check_live_source_unit(live_unit):
        diagnostics.append("source_unit_drift")
        return AssessedSensorReading(False, None, None, tuple(diagnostics))
    decoded = sensor.sensor_input.decode(raw)
    if decoded.diagnostic is not None:
        diagnostics.append(decoded.diagnostic)
    if not decoded.available:
        return AssessedSensorReading(False, None, None, tuple(diagnostics))
    if sensor.numeric_bounds is not None:
        value = decoded.value
        if (
            type(value) is not float
            or not sensor.numeric_bounds[0] <= value <= sensor.numeric_bounds[1]
        ):
            diagnostics.append("numeric_out_of_bounds")
            return AssessedSensorReading(False, None, None, tuple(diagnostics))
    fact_value = decoded.value.value if type(decoded.value) is PreparedPayload else decoded.value
    return AssessedSensorReading(True, fact_value, sensor.reliability, tuple(diagnostics))
