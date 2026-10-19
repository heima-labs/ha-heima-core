"""Staged Layer-2 read inventory before an HA intake is allowed to run."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.payloads import MAX_PAYLOAD_BYTES
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedReadBindingInventory,
    StagedSensorRead,
    StateReadBinding,
)


def test_inventory_keeps_one_result_identity_per_sensor_not_per_entity():
    inventory = StagedReadBindingInventory(
        "generation-1",
        (
            StagedSensorRead("temperature", AttributeReadBinding("climate.room", "temperature")),
            StagedSensorRead("action", AttributeReadBinding("climate.room", "hvac_action")),
            StagedSensorRead("state", StateReadBinding("climate.room")),
            StagedSensorRead("calendar", CalendarWindowReadBinding("calendar.home")),
        ),
    )
    assert inventory.binding_ids == ("temperature", "action", "state", "calendar")
    assert inventory.sensors[0].binding.source == "attribute"
    assert inventory.sensors[2].binding.source == "state"
    assert inventory.sensors[3].binding.source == "calendar_windows"


def test_empty_generation_is_an_explicit_immutable_inventory():
    inventory = StagedReadBindingInventory("generation-1", ())
    assert inventory.binding_ids == ()
    with pytest.raises(TypeError, match="immutable tuple"):
        StagedReadBindingInventory("generation-1", [])


def test_generation_identity_must_fit_the_persisted_projection():
    allowed = MAX_PAYLOAD_BYTES - len(b'{"generation_id":""}')
    StagedReadBindingInventory("x" * (allowed - 1), ())
    StagedReadBindingInventory("x" * allowed, ())
    with pytest.raises(ValueError):
        StagedReadBindingInventory("x" * (allowed + 1), ())
    with pytest.raises(TypeError, match="primitive string"):
        StagedReadBindingInventory(1, ())


def test_duplicate_sensor_id_rejects_even_when_bindings_differ():
    with pytest.raises(ValueError, match="duplicate Sensor id"):
        StagedReadBindingInventory(
            "generation-1",
            (
                StagedSensorRead("same", StateReadBinding("sensor.one")),
                StagedSensorRead("same", StateReadBinding("sensor.two")),
            ),
        )


@pytest.mark.parametrize(
    "factory,args",
    [
        (StateReadBinding, ("",)),
        (AttributeReadBinding, ("sensor.one", "")),
        (CalendarWindowReadBinding, ("",)),
        (StagedSensorRead, ("", StateReadBinding("sensor.one"))),
    ],
)
def test_empty_identity_or_path_is_rejected(factory, args):
    with pytest.raises(ValueError, match="nonempty"):
        factory(*args)


@pytest.mark.parametrize(
    "factory,args",
    [
        (StateReadBinding, ("sensor.one", "attribute")),
        (AttributeReadBinding, ("sensor.one", "value", "state")),
        (CalendarWindowReadBinding, ("calendar.one", "state")),
    ],
)
def test_wrong_source_is_rejected(factory, args):
    with pytest.raises(ValueError, match="wrong source"):
        factory(*args)


@pytest.mark.parametrize("entity_id", ["sensor.events", "calendar", "calendar.", "calendar..bad"])
def test_calendar_binding_requires_a_calendar_entity(entity_id):
    with pytest.raises(ValueError, match="calendar.* entity"):
        CalendarWindowReadBinding(entity_id)


def test_foreign_binding_and_mutated_nested_value_reject_at_staging():
    with pytest.raises(TypeError, match="concrete read binding"):
        StagedSensorRead("sensor", object())
    binding = StateReadBinding("sensor.one")
    object.__setattr__(binding, "entity_id", "")
    with pytest.raises(ValueError, match="nonempty"):
        StagedSensorRead("sensor", binding)


@pytest.mark.parametrize(
    "factory,args",
    [
        (StateReadBinding, (1,)),
        (AttributeReadBinding, ("sensor.one", 1)),
        (StagedSensorRead, (1, StateReadBinding("sensor.one"))),
    ],
)
def test_identifiers_require_primitive_text(factory, args):
    with pytest.raises(TypeError, match="primitive string"):
        factory(*args)


@settings(max_examples=30, deadline=None)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=5), unique=True, max_size=15))
def test_property_every_distinct_sensor_remains_in_inventory(ids):
    sensors = tuple(
        StagedSensorRead(sensor_id, StateReadBinding("sensor.shared")) for sensor_id in ids
    )
    inventory = StagedReadBindingInventory("generation-1", sensors)
    assert inventory.binding_ids == tuple(ids)
    assert len(inventory.binding_ids) == len(ids)
