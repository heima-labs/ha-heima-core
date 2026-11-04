"""Derive CA4-153 value contracts from closed staged Sensor inputs."""

from typing import cast

from ..contracts.fact_value_contract import FactValueContract
from ..contracts.payloads import PreparedPayload
from .calendar_interpretation import CalendarInterpretation
from .mapping_interpretation import NO_DEFAULT, MappingInterpretation
from .numeric_interpretation import BucketInterpretation, NumericInterpretation
from .person_state_interpretation import PersonStateInterpretation
from .sensor_input_staging import StagedSensorInput
from .staging_error import StagingFailure


def _categories(values: set[str]) -> FactValueContract:
    return FactValueContract(
        "categorical", tuple(sorted(values, key=lambda value: value.encode("utf-16-be")))
    )


def derive_sensor_value_contract(staged: StagedSensorInput) -> FactValueContract:
    """Return the output kind, vocabulary or canonical unit, never a live value."""
    interpretation = staged.interpretation
    if type(interpretation) is NumericInterpretation:
        contract = staged.unit_contract
        if contract is None:
            raise StagingFailure("required", None, "Numeric Sensor has no staged unit contract")
        return FactValueContract("numeric", canonical_unit=contract.canonical_unit)
    if type(interpretation) is BucketInterpretation:
        return _categories({bucket.label for bucket in interpretation.buckets})
    if type(interpretation) is CalendarInterpretation:
        return _categories(set(interpretation.classifier.keywords))
    if type(interpretation) is PersonStateInterpretation:
        return FactValueContract("boolean")
    if type(interpretation) is MappingInterpretation:
        outputs = [prepared.value for prepared in interpretation.mapping.values()]
        if interpretation.default is not NO_DEFAULT:
            outputs.append(cast(PreparedPayload, interpretation.default).value)
        if outputs and all(type(value) is bool for value in outputs):
            return FactValueContract("boolean")
        if outputs and all(type(value) is str and value for value in outputs):
            return _categories(set(cast(list[str], outputs)))
        raise StagingFailure(
            "invalid_value", "/mapping", "Mapping Sensor output has no valid CA4-154 value contract"
        )
    raise StagingFailure("unsupported", None, "Sensor has an unknown interpretation")
