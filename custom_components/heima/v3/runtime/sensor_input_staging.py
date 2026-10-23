"""Stage one Layer-2 Sensor's read/interpretation pairing before composition."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.payloads import PreparedPayload
from .calendar_interpretation import CalendarInterpretation
from .mapping_interpretation import MappingInterpretation
from .numeric_interpretation import (
    BucketInterpretation,
    NumericInterpretation,
    StagedQuantitativeUnitContract,
)
from .person_state_interpretation import PersonStateInterpretation
from .read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)

type SensorInterpretation = (
    MappingInterpretation
    | NumericInterpretation
    | BucketInterpretation
    | CalendarInterpretation
    | PersonStateInterpretation
)
type PreparedSensorValue = PreparedPayload | float | str | None
type InputDiagnostic = Literal[
    "invalid_raw_type",
    "invalid_calendar_input",
    "invalid_numeric_input",
    "invalid_converted_number",
]


@dataclass(frozen=True, slots=True)
class PreparedSensorInput:
    available: bool
    value: PreparedSensorValue
    diagnostic: InputDiagnostic | None


@dataclass(frozen=True, slots=True, init=False)
class StagedSensorInput:
    """Validated input shape only; this does not prove a complete Sensor generation."""

    read: StagedSensorRead
    interpretation: SensorInterpretation
    unit_contract: StagedQuantitativeUnitContract | None
    expected_unit: str | None

    def __init__(self) -> None:
        raise TypeError("Stage a Sensor input before evaluation")

    def check_live_source_unit(self, live_unit: object) -> bool:
        """Gate quantitative HA-state metadata; diagnostic delivery belongs to owner."""
        contract = self.unit_contract
        if contract is None or contract.source_unit_authority != "ha_state_metadata":
            return True
        return type(live_unit) is str and live_unit == contract.source_unit

    def decode(self, raw: object) -> PreparedSensorInput:
        interpretation = self.interpretation
        if type(interpretation) is MappingInterpretation:
            mapped = interpretation.decode(raw)
            return PreparedSensorInput(mapped.available, mapped.value, mapped.diagnostic)
        if type(interpretation) is PersonStateInterpretation:
            person_state = interpretation.decode(raw)
            return PreparedSensorInput(
                person_state.available, person_state.value, person_state.diagnostic
            )
        if type(interpretation) is CalendarInterpretation:
            calendar = interpretation.decode(raw)
            return PreparedSensorInput(calendar.available, calendar.value, calendar.diagnostic)
        contract = self.unit_contract
        if contract is None:
            raise RuntimeError("Staged numeric input has no unit contract")
        if type(interpretation) is NumericInterpretation:
            numeric = interpretation.decode(raw, contract)
            return PreparedSensorInput(numeric.available, numeric.value, numeric.diagnostic)
        if type(interpretation) is BucketInterpretation:
            bucket = interpretation.decode(raw, contract)
            return PreparedSensorInput(bucket.available, bucket.value, bucket.diagnostic)
        raise RuntimeError("Staged Sensor input has no known interpretation")


def stage_sensor_input(
    read: StagedSensorRead,
    interpretation: SensorInterpretation,
    *,
    unit_contract: StagedQuantitativeUnitContract | None = None,
    expected_unit: str | None = None,
    staged_source_unit: object = None,
) -> StagedSensorInput:
    """Resolve the read shape and quantitative unit authority before cycles."""
    if type(read) is not StagedSensorRead:
        raise TypeError("Sensor input needs a concrete staged read")
    read.__post_init__()
    binding = read.binding
    if type(binding) is CalendarWindowReadBinding:
        if type(interpretation) is not CalendarInterpretation:
            raise ValueError("Calendar binding requires calendar interpretation")
        if expected_unit is not None:
            raise ValueError("Calendar binding has no source unit expectation")
    elif type(binding) in (StateReadBinding, AttributeReadBinding):
        if type(interpretation) not in (
            MappingInterpretation,
            PersonStateInterpretation,
            NumericInterpretation,
            BucketInterpretation,
        ):
            raise ValueError("State or attribute binding requires a compatible interpretation")
    else:
        raise TypeError("Sensor input has an unknown read binding")
    quantitative = type(interpretation) in (NumericInterpretation, BucketInterpretation)
    if type(interpretation) is PersonStateInterpretation and type(binding) is not StateReadBinding:
        raise ValueError("Person state interpretation requires a state binding")
    if quantitative != (type(unit_contract) is StagedQuantitativeUnitContract):
        raise ValueError("Only quantitative interpretation requires a staged unit contract")
    if expected_unit is not None:
        if type(expected_unit) is not str:
            raise TypeError("Sensor unit expectation must be a primitive string")
        canonical_json_bytes(expected_unit)
    if quantitative:
        assert unit_contract is not None
        if unit_contract.source_unit_authority == "ha_state_metadata":
            if type(binding) is not StateReadBinding:
                raise ValueError("HA state unit authority needs a state binding")
            if expected_unit != unit_contract.source_unit or staged_source_unit != expected_unit:
                raise ValueError("HA state unit must match the staged source contract")
        elif type(binding) is not AttributeReadBinding:
            raise ValueError("Declared attribute unit needs an attribute binding")
    result = object.__new__(StagedSensorInput)
    object.__setattr__(result, "read", read)
    object.__setattr__(result, "interpretation", interpretation)
    object.__setattr__(result, "unit_contract", unit_contract)
    object.__setattr__(result, "expected_unit", expected_unit)
    return result
