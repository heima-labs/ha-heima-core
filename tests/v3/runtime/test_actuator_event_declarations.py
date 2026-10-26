"""CA4-159 exact Layer-0 events derived from staged Actuator channels."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_event_declarations import (
    actuator_event_declarations,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones


def _channel(name="on_off"):
    return ActuatorChannel(name, "binary", "binary_state_v1", "ha_binary_v1")


def _actuator(actuator_id, room, *, channels=None):
    return ActuatorDefinition(
        actuator_id,
        f"light.{actuator_id}",
        Location("room", room_id=room),
        channels=(_channel(),) if channels is None else channels,
    )


def _stage(*actuators):
    rooms = stage_rooms(
        (Room("living", None, "Living", 0), Room("bed", None, "Bed", 0)),
        ha_area_names={},
    )
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    binding = CoreChannelBinding(
        "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
    )
    return stage_actuators(
        tuple(actuators),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={f"light.{item.actuator_id}": item.actuator_id for item in actuators},
        core_bindings=(binding,),
    )


def _projection(records):
    return tuple((record.fact_type, record.where.key, record.owner_id) for record in records)


def test_channel_room_declares_both_exact_events():
    records = actuator_event_declarations(_stage(_actuator("lamp", "living")))
    assert _projection(records) == (
        ("actuator.manual_control", ("room", "living"), "layer0.manual_control_ingress"),
        ("manual_hold.lifecycle", ("room", "living"), "layer0.divergence_hold"),
    )


def test_same_room_deduplicates_while_two_rooms_remain_distinct():
    records = actuator_event_declarations(
        _stage(_actuator("lamp", "living"), _actuator("plug", "living"), _actuator("bed", "bed"))
    )
    assert len(records) == 4
    assert {record.where.room_id for record in records} == {"living", "bed"}


def test_no_channel_means_no_event_producer_and_no_runtime_enumeration():
    assert actuator_event_declarations(_stage()) == ()
    assert actuator_event_declarations(_stage(_actuator("lamp", "living", channels=()))) == ()


def test_wrong_staged_inventory_rejected():
    with pytest.raises(TypeError, match="staged Actuator"):
        actuator_event_declarations((_actuator("lamp", "living"),))


@settings(max_examples=30)
@given(st.lists(st.sampled_from(["living", "bed"]), min_size=1, max_size=5))
def test_property_order_and_duplicate_actuators_do_not_change_room_inventory(rooms):
    actuators = tuple(_actuator(f"lamp_{index}", room) for index, room in enumerate(rooms))
    forward = actuator_event_declarations(_stage(*actuators))
    backward = actuator_event_declarations(_stage(*reversed(actuators)))
    assert forward == backward
    assert len(forward) == 2 * len(set(rooms))
