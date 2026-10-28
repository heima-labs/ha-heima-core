"""Shared builders extracted from runtime/test_sensor_input_staging.py."""

from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)


def calendar():
    return stage_calendar_interpretation(
        stage_keyword_classifier({"holiday": ["holiday"]}, ["holiday"])
    )
