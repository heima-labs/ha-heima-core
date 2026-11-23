"""Typed restart decode for a Layer-2 calendar Sensor."""

from typing import cast

from ..runtime.calendar_interpretation import (
    CalendarInterpretation,
    KeywordClassifier,
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from ..runtime.sensor_input_staging import StagedSensorInput, stage_sensor_input
from ..runtime.sensor_staging import (
    PhysicalEvidenceAdmission,
    PhysicalEvidenceVacancy,
    RecoveryObservation,
    SensorDefinition,
)
from .decode_layer2_mapping_sensor import _location, _read, _record, _window


def _classifier(value: object) -> KeywordClassifier:
    row = _record(value, KeywordClassifier, {"keywords", "priority_order"})
    raw_keywords = row["keywords"]
    if (
        type(raw_keywords) is not dict
        or raw_keywords.keys() != {"$map"}
        or type(raw_keywords["$map"]) is not list
    ):
        raise ValueError("Calendar classifier archive needs canonical keyword pairs")
    keywords: dict[str, list[str]] = {}
    for pair in raw_keywords["$map"]:
        if (
            type(pair) is not list
            or len(pair) != 2
            or type(pair[0]) is not str
            or type(pair[1]) is not list
            or any(type(word) is not str for word in pair[1])
        ):
            raise ValueError("Calendar classifier archive needs string keyword lists")
        if pair[0] in keywords:
            raise ValueError("Calendar classifier archive has duplicate categories")
        keywords[pair[0]] = cast(list[str], pair[1])
    priority = row["priority_order"]
    if type(priority) is not list or any(type(item) is not str for item in priority):
        raise ValueError("Calendar classifier archive needs a string priority list")
    return stage_keyword_classifier(keywords, cast(list[str], priority))


def _input(value: object) -> StagedSensorInput:
    row = _record(
        value, StagedSensorInput, {"read", "interpretation", "unit_contract", "expected_unit"}
    )
    if row["unit_contract"] is not None or row["expected_unit"] is not None:
        raise ValueError("Calendar Sensor archive cannot carry a unit contract")
    interpreted = _record(row["interpretation"], CalendarInterpretation, {"classifier"})
    return stage_sensor_input(
        _read(row["read"]),
        stage_calendar_interpretation(_classifier(interpreted["classifier"])),
    )


def decode_layer2_calendar_sensor(value: object) -> SensorDefinition:
    """Rebuild and revalidate one archived calendar Sensor definition."""
    row = _record(
        value,
        SensorDefinition,
        {
            "sensor_input",
            "where",
            "fact_type",
            "device_id",
            "related_opening_id",
            "max_source_age",
            "numeric_bounds",
            "expected_device_class",
            "expected_state_class",
            "reliability",
            "physical_evidence_admission",
            "physical_evidence_vacancy",
            "recovery_observation",
            "correlation_group",
            "display_name",
        },
    )
    if row["numeric_bounds"] is not None:
        raise ValueError("Calendar Sensor archive cannot carry numeric bounds")
    return SensorDefinition(
        sensor_input=_input(row["sensor_input"]),
        where=_location(row["where"]),
        fact_type=cast(str, row["fact_type"]),
        device_id=cast(str | None, row["device_id"]),
        related_opening_id=cast(str | None, row["related_opening_id"]),
        max_source_age=_window(row["max_source_age"]),
        expected_device_class=cast(str | None, row["expected_device_class"]),
        expected_state_class=cast(str | None, row["expected_state_class"]),
        reliability=cast(float, row["reliability"]),
        physical_evidence_admission=cast(
            PhysicalEvidenceAdmission | None, row["physical_evidence_admission"]
        ),
        physical_evidence_vacancy=cast(
            PhysicalEvidenceVacancy | None, row["physical_evidence_vacancy"]
        ),
        recovery_observation=cast(RecoveryObservation, row["recovery_observation"]),
        correlation_group=cast(str | None, row["correlation_group"]),
        display_name=cast(str | None, row["display_name"]),
    )
