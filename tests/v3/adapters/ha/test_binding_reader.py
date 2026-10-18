"""HA in-memory binding extraction before Layer-2 interpretation."""

from dataclasses import dataclass

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.binding_reader import (
    HABindingReader,
    RawBindingInput,
)
from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.runtime.active_intake import collect_active_intake
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedReadBindingInventory,
    StagedSensorRead,
    StateReadBinding,
)


@dataclass(frozen=True)
class FakeState:
    state: str
    attributes: dict[str, object]


class FakeStates:
    def __init__(self, values):
        self.values = values
        self.calls = []

    def get(self, entity_id):
        self.calls.append(entity_id)
        return self.values.get(entity_id)


def sensor(binding):
    return StagedSensorRead("one", binding)


def test_state_and_attribute_read_their_declared_raw_paths():
    states = FakeStates(
        {"climate.room": FakeState("heat", {"temperature": 19.5, "empty": None})}
    )
    seen = []
    reader = HABindingReader(
        states, lambda item, raw: seen.append((item.sensor_id, raw)) or True
    )
    assert reader.read_sensor(sensor(StateReadBinding("climate.room")))
    assert reader.read_sensor(
        sensor(AttributeReadBinding("climate.room", "temperature"))
    )
    assert reader.read_sensor(sensor(AttributeReadBinding("climate.room", "empty")))
    assert seen == [("one", "heat"), ("one", 19.5), ("one", None)]
    assert states.calls == ["climate.room"] * 3


@pytest.mark.parametrize(
    "state,binding",
    [
        (None, StateReadBinding("sensor.one")),
        (FakeState("unknown", {}), StateReadBinding("sensor.one")),
        (FakeState("unavailable", {}), AttributeReadBinding("sensor.one", "value")),
        (FakeState("ok", {}), AttributeReadBinding("sensor.one", "value")),
    ],
)
def test_missing_or_unreadable_path_is_explicitly_unavailable(state, binding):
    states = FakeStates({"sensor.one": state})
    seen = []
    reader = HABindingReader(states, lambda _, raw: seen.append(raw) or True)
    assert reader.read_sensor(sensor(binding)) is False
    assert seen == []
    assert states.calls == ["sensor.one"]


def test_each_sensor_gets_a_new_in_memory_lookup():
    class ChangingStates:
        def __init__(self):
            self.calls = 0

        def get(self, entity_id):
            assert entity_id == "sensor.one"
            self.calls += 1
            return FakeState(str(self.calls), {})

    states = ChangingStates()
    seen = []
    reader = HABindingReader(states, lambda _, raw: seen.append(raw) or True)
    binding = sensor(StateReadBinding("sensor.one"))
    assert reader.read_sensor(binding)
    assert reader.read_sensor(binding)
    assert seen == ["1", "2"]
    assert states.calls == 2


def test_calendar_requires_ready_active_now_extraction():
    binding = sensor(CalendarWindowReadBinding("calendar.home"))
    states = FakeStates({})
    with pytest.raises(RuntimeError, match="unavailable"):
        HABindingReader(states, lambda _, raw: True).read_sensor(binding)
    seen = []
    reader = HABindingReader(
        states,
        lambda _, raw: seen.append(raw) or False,
        calendar_active_now=lambda _: RawBindingInput(()),
    )
    assert reader.read_sensor(binding) is False
    assert seen == [()]
    failed = HABindingReader(
        states,
        lambda *_: pytest.fail("interpretation ran"),
        calendar_active_now=lambda _: None,
    )
    assert failed.read_sensor(binding) is False
    assert states.calls == []


def test_interpretation_failure_or_invalid_result_does_not_claim_availability():
    states = FakeStates({"sensor.one": FakeState("unmapped", {})})
    binding = sensor(StateReadBinding("sensor.one"))
    assert HABindingReader(states, lambda *_: False).read_sensor(binding) is False
    with pytest.raises(TypeError, match="boolean"):
        HABindingReader(states, lambda *_: 1).read_sensor(binding)


def test_reader_can_supply_complete_mixed_intake_to_existing_coordinator():
    inventory = StagedReadBindingInventory(
        "generation-1",
        (
            StagedSensorRead("state", StateReadBinding("climate.room")),
            StagedSensorRead(
                "attribute", AttributeReadBinding("climate.room", "temperature")
            ),
        ),
    )
    states = FakeStates({"climate.room": FakeState("heat", {})})
    reader = HABindingReader(states, lambda _, raw: True)
    result = collect_active_intake(
        barrier=CycleInputBarrier(8, "2026-10-18T10:00:00.000000+00:00", 0),
        current_inventory=lambda: inventory,
        read_sensor=reader.read_sensor,
        source_health=lambda: True,
    )
    assert result.binding_count == 2
    assert states.calls == ["climate.room", "climate.room"]


@settings(max_examples=25, deadline=None)
@given(st.text(alphabet="abc012", min_size=1, max_size=20))
def test_property_state_read_preserves_each_raw_string(value):
    states = FakeStates({"sensor.one": FakeState(value, {})})
    seen = []
    reader = HABindingReader(states, lambda _, raw: seen.append(raw) or True)
    assert reader.read_sensor(sensor(StateReadBinding("sensor.one")))
    assert seen == [value]
