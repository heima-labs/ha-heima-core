"""Layer-2 calendar vocabulary and active-window interpretation."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader, RawBindingInput
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.timing import CalendarWindow
from custom_components.heima.v3.runtime.calendar_interpretation import (
    CalendarReadResult,
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    CalendarWindowReadBinding,
    StagedSensorRead,
)


def _window(summary):
    return CalendarWindow(
        EvidenceInstant("2026-10-19T08:00:00.000000+00:00"),
        EvidenceInstant("2026-10-19T09:00:00.000000+00:00"),
        summary,
        "calendar.home",
    )


def test_classifier_normalizes_nfkc_case_and_whitespace_without_changing_source():
    classifier = stage_keyword_classifier({"holiday": ["Casa  Vacanza"]}, ["holiday"])
    raw = "Riunione: ＣＡＳＡ\tｖａｃａｎｚａ"
    assert classifier.classify((raw,)) == "holiday"
    assert raw == "Riunione: ＣＡＳＡ\tｖａｃａｎｚａ"
    assert classifier.keywords["holiday"] == ("Casa  Vacanza",)
    with pytest.raises(TypeError):
        classifier.keywords["holiday"] = ("changed",)


def test_calendar_uses_only_supplied_active_windows_and_priority_across_events():
    classifier = stage_keyword_classifier(
        {"workday": ["work"], "holiday": ["holiday"]},
        ["holiday", "workday"],
    )
    calendar = stage_calendar_interpretation(classifier)
    active = (_window("work meeting"), _window("holiday break"))
    assert calendar.decode(active) == CalendarReadResult(True, "holiday", None)
    assert calendar.decode(active[:1]) == CalendarReadResult(True, "workday", None)
    assert calendar.decode(()) == CalendarReadResult(False, None, None)
    assert calendar.decode((_window("unrelated"),)) == CalendarReadResult(False, None, None)
    assert active[0].summary == "work meeting"


def test_empty_vocabulary_is_a_valid_explicit_no_signal_configuration():
    classifier = stage_keyword_classifier({}, [])
    assert classifier.classify(("any event",)) is None
    assert stage_calendar_interpretation(classifier).decode((_window("any event"),)) == (
        CalendarReadResult(False, None, None)
    )


@pytest.mark.parametrize(
    ("keywords", "priority", "message"),
    [
        ({"a": ["one"], "b": ["two"]}, ["a"], "exactly once"),
        ({"a": ["one"], "b": ["two"]}, ["a", "a"], "exactly once"),
        ({"a": ["one"]}, ["b"], "missing or extra"),
        ({"a": []}, ["a"], "nonempty keyword list"),
        ({"a": "one"}, ["a"], "nonempty keyword list"),
        ({"a": [" "]}, ["a"], "nonempty after normalization"),
        ({"a": ["one", "\t"]}, ["a"], "nonempty after normalization"),
    ],
)
def test_staging_rejects_incomplete_or_unsafe_vocabulary(keywords, priority, message):
    with pytest.raises(ValueError, match=message):
        stage_keyword_classifier(keywords, priority)


def test_staging_checks_classifier_category_as_a_house_fact_value():
    with pytest.raises(ValueError, match="payload_too_large"):
        stage_keyword_classifier({"x" * 9000: ["word"]}, ["x" * 9000])


def test_invalid_runtime_calendar_input_is_unavailable_with_diagnostic():
    calendar = stage_calendar_interpretation(stage_keyword_classifier({"a": ["one"]}, ["a"]))
    assert calendar.decode([_window("one")]) == CalendarReadResult(
        False, None, "invalid_calendar_input"
    )
    assert calendar.decode(("one",)) == CalendarReadResult(False, None, "invalid_calendar_input")
    assert calendar.decode((_window("one"), 1)) == CalendarReadResult(
        False, None, "invalid_calendar_input"
    )


def test_ha_binding_port_passes_only_current_active_windows_to_calendar_interpretation():
    class EmptyStates:
        def get(self, _entity_id):
            raise AssertionError("Calendar reading must not query the HA state registry")

    classifier = stage_keyword_classifier(
        {"holiday": ["holiday"], "work": ["work"]}, ["holiday", "work"]
    )
    calendar = stage_calendar_interpretation(classifier)
    seen = []
    reader = HABindingReader(
        EmptyStates(),
        lambda _sensor, raw: seen.append(calendar.decode(raw)) or seen[-1].available,
        calendar_active_now=lambda entity_id: (
            RawBindingInput((_window("work meeting"),)) if entity_id == "calendar.home" else None
        ),
    )
    sensor = StagedSensorRead("calendar", CalendarWindowReadBinding("calendar.home"))
    assert reader.read_sensor(sensor) is True
    assert seen == [CalendarReadResult(True, "work", None)]


@given(texts=st.lists(st.sampled_from(["alpha", "beta", "unrelated"]), max_size=12).map(tuple))
@settings(max_examples=30)
def test_property_priority_is_stable_for_any_supplied_event_order(texts):
    classifier = stage_keyword_classifier({"a": ["alpha"], "b": ["beta"]}, ["b", "a"])
    expected = "b" if "beta" in texts else "a" if "alpha" in texts else None
    assert classifier.classify(texts) == expected
    assert classifier.classify(tuple(reversed(texts))) == expected
