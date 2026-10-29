"""Exact active-inventory membership and visible generation fencing."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.runtime.active_intake import collect_active_intake
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedReadBindingInventory,
    StagedSensorRead,
    StateReadBinding,
)

WHEN = "2026-10-18T10:00:00.000000+00:00"


def inventory(*ids):
    return StagedReadBindingInventory(
        "generation-1",
        tuple(
            StagedSensorRead(sensor_id, StateReadBinding("sensor.shared"))
            for sensor_id in ids
        ),
    )


def barrier():
    return CycleInputBarrier(8, WHEN, 0)


def test_barrier_capture_follows_complete_ha_read_and_anchors_continuity():
    active = inventory("one", "two")
    order = []

    def health():
        order.append("health")
        return True

    def read(sensor):
        order.append(sensor.sensor_id)
        return sensor.sensor_id == "one"

    def capture():
        order.append("barrier")
        return barrier()

    evidence = collect_active_intake(
        cycle_id=8,
        capture_barrier=capture,
        current_inventory=lambda: active,
        read_sensor=read,
        source_health=health,
    )
    assert order == ["health", "one", "two", "health", "barrier"]
    continuity = InProcessContinuity((), generation_id="generation-1")
    continuity.establish_intake(evidence)
    assert (
        continuity.snapshot(evidence.barrier, ()).process_metadata_trustworthy is True
    )


def test_reads_every_sensor_once_even_when_they_share_one_ha_entity():
    active = StagedReadBindingInventory(
        "generation-1",
        (
            StagedSensorRead("state", StateReadBinding("climate.room")),
            StagedSensorRead(
                "temperature", AttributeReadBinding("climate.room", "temperature")
            ),
        ),
    )
    seen = []
    health_calls = []

    def read(sensor):
        seen.append(sensor.sensor_id)
        return sensor.sensor_id == "state"

    def health():
        health_calls.append(True)
        return True

    result = collect_active_intake(
        cycle_id=8,
        capture_barrier=barrier,
        current_inventory=lambda: active,
        read_sensor=read,
        source_health=health,
    )
    assert seen == ["state", "temperature"]
    assert health_calls == [True, True]
    assert result.binding_count == 2
    assert result.generation_id == "generation-1"
    all_available = collect_active_intake(
        cycle_id=8,
        capture_barrier=barrier,
        current_inventory=lambda: active,
        read_sensor=lambda _: True,
        source_health=lambda: True,
    )
    assert result.availability_fingerprint != all_available.availability_fingerprint


def test_other_staged_channel_must_have_an_explicit_availability_result():
    active = inventory("motion")
    kwargs = {
        "cycle_id": 8,
        "capture_barrier": barrier,
        "current_inventory": lambda: active,
        "read_sensor": lambda _: True,
        "source_health": lambda: True,
        "other_binding_ids": ("actuator:lamp:on_off",),
    }
    with pytest.raises(ValueError, match="lacks a result"):
        collect_active_intake(**kwargs)
    result = collect_active_intake(
        **kwargs,
        other_results=(("actuator:lamp:on_off", False),),
    )
    assert result.binding_count == 2


def test_empty_inventory_still_checks_health_and_active_pointer():
    active = inventory()
    calls = []

    def current():
        calls.append("current")
        return active

    result = collect_active_intake(
        cycle_id=8,
        capture_barrier=barrier,
        current_inventory=current,
        read_sensor=lambda _: pytest.fail("unexpected read"),
        source_health=lambda: True,
    )
    assert result.binding_count == 0
    assert calls == ["current", "current", "current"]


def test_replacement_with_same_generation_id_rejects_completed_intake():
    first = inventory("one")
    replacement = inventory("one")
    active = [first]
    seen = []

    def read(sensor):
        seen.append(sensor.sensor_id)
        active[0] = replacement
        return True

    with pytest.raises(RuntimeError, match="changed during intake"):
        collect_active_intake(
            cycle_id=8,
            capture_barrier=barrier,
            current_inventory=lambda: active[0],
            read_sensor=read,
            source_health=lambda: True,
        )
    assert seen == ["one"]


def test_inventory_replacement_during_barrier_capture_rejects_evidence():
    first = inventory("one")
    replacement = inventory("one")
    active = [first]

    def capture():
        active[0] = replacement
        return barrier()

    with pytest.raises(RuntimeError, match="during barrier capture"):
        collect_active_intake(
            cycle_id=8,
            capture_barrier=capture,
            current_inventory=lambda: active[0],
            read_sensor=lambda _: False,
            source_health=lambda: True,
        )


def test_capture_for_another_cycle_rejects_completed_read():
    active = inventory("one")
    with pytest.raises(ValueError, match="another cycle"):
        collect_active_intake(
            cycle_id=8,
            capture_barrier=lambda: CycleInputBarrier(9, WHEN, 0),
            current_inventory=lambda: active,
            read_sensor=lambda _: True,
            source_health=lambda: True,
        )


@pytest.mark.parametrize(
    "health_values,error", [([False], "before"), ([True, False], "after")]
)
def test_unhealthy_source_prevents_evidence(health_values, error):
    values = iter(health_values)
    seen = []
    captures = []
    with pytest.raises(ValueError, match=error):
        collect_active_intake(
            cycle_id=8,
            capture_barrier=lambda: captures.append(True) or barrier(),
            current_inventory=lambda: inventory("one"),
            read_sensor=lambda sensor: seen.append(sensor.sensor_id) or False,
            source_health=lambda: next(values),
        )
    assert seen == ([] if error == "before" else ["one"])
    assert captures == []


@pytest.mark.parametrize(
    "port,error",
    [
        ("current_inventory", "inventory port"),
        ("read_sensor", "read port"),
        ("source_health", "health port"),
        ("capture_barrier", "barrier capture port"),
    ],
)
def test_missing_callable_port_rejects_before_read(port, error):
    active = inventory("one")
    ports = {
        "current_inventory": lambda: active,
        "read_sensor": lambda _: True,
        "source_health": lambda: True,
        "capture_barrier": barrier,
    }
    ports[port] = None
    with pytest.raises(TypeError, match=error):
        collect_active_intake(cycle_id=8, **ports)


@settings(max_examples=25, deadline=None)
@given(
    st.dictionaries(
        st.text(alphabet="abcd", min_size=1, max_size=5), st.booleans(), max_size=12
    )
)
def test_property_each_active_sensor_is_read_exactly_once(values):
    active = inventory(*values)
    seen = []

    def read(sensor):
        seen.append(sensor.sensor_id)
        return values[sensor.sensor_id]

    result = collect_active_intake(
        cycle_id=8,
        capture_barrier=barrier,
        current_inventory=lambda: active,
        read_sensor=read,
        source_health=lambda: True,
    )
    assert seen == list(values)
    assert result.binding_count == len(values)
