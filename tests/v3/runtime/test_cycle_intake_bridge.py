"""Post-read cycle barrier, continuity anchor and same-cycle history handoff."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.cycle_intake_bridge import (
    establish_first_cycle_intake,
    freeze_cycle_history_after_intake,
)
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    HistoryViewRequirement,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedReadBindingInventory,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer
from tests.v3.runtime.test_cycle_runner import setup
from tests.v3.runtime.test_cycle_runner_history import EVENT, ROOM


def inventory(*ids: str, generation_id: str = "generation-1") -> StagedReadBindingInventory:
    return StagedReadBindingInventory(
        generation_id,
        tuple(StagedSensorRead(item, StateReadBinding(f"sensor.{item}")) for item in ids),
    )


def declarations():
    producer = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(
            EventProducerDeclaration(
                "actuator.manual_control", ROOM, "layer0.manual_control_ingress"
            ),
        ),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )
    staged = stage_history_view_requirements(
        (HistoryViewRequirement("events", EVENT, Window(10), "event_occurrences"),),
        producers=producer,
        retained_horizons={EVENT: Window(900)},
    )
    return {"consumer": staged}


def test_read_order_and_exact_barrier_anchor_then_frozen_history():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    active = inventory("one", "two")
    continuity = InProcessContinuity((EVENT,), generation_id="generation-1")
    order = []

    def health():
        order.append("health")
        return True

    def read(sensor):
        order.append(sensor.sensor_id)
        return sensor.sensor_id == "one"

    evidence = establish_first_cycle_intake(
        runner,
        lease,
        continuity,
        current_inventory=lambda: active,
        read_sensor=read,
        source_health=health,
    )
    assert order == ["health", "one", "two", "health"]
    assert evidence.barrier is runner.capture_after_intake(lease)
    assert evidence.binding_count == 2
    assert continuity.snapshot(evidence.barrier, (EVENT,)).process_metadata_trustworthy
    view = freeze_cycle_history_after_intake(
        runner,
        lease,
        evidence,
        continuity,
        declarations(),
        StateTransitionBuffer({}),
        EventOccurrenceBuffer({EVENT: Window(900)}),
    )
    assert view.barrier is evidence.barrier
    assert view.reader_for("consumer").read("events") is None  # insufficient startup history


@pytest.mark.parametrize("available", [False, True])
def test_empty_or_unavailable_binding_is_still_complete_intake(available):
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    continuity = InProcessContinuity((), generation_id="generation-1")
    active = inventory("one")
    evidence = establish_first_cycle_intake(
        runner,
        lease,
        continuity,
        current_inventory=lambda: active,
        read_sensor=lambda _: available,
        source_health=lambda: True,
    )
    assert evidence.binding_count == 1
    assert continuity.snapshot(evidence.barrier, ()).process_metadata_trustworthy


def test_bad_health_does_not_capture_or_anchor():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    continuity = InProcessContinuity((), generation_id="generation-1")
    with pytest.raises(ValueError, match="after intake"):
        establish_first_cycle_intake(
            runner,
            lease,
            continuity,
            current_inventory=lambda: inventory("one"),
            read_sensor=lambda _: False,
            source_health=iter((True, False)).__next__,
        )
    with pytest.raises(RuntimeError, match="captured intake barrier"):
        runner.complete(lease, ())


def test_foreign_generation_does_not_anchor_continuity():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    continuity = InProcessContinuity((), generation_id="generation-1")
    active = inventory(generation_id="generation-2")
    with pytest.raises(ValueError, match="another generation"):
        establish_first_cycle_intake(
            runner,
            lease,
            continuity,
            current_inventory=lambda: active,
            read_sensor=lambda _: True,
            source_health=lambda: True,
        )
    assert not continuity.snapshot(
        runner.capture_after_intake(lease), ()
    ).process_metadata_trustworthy


def test_foreign_lease_evidence_cannot_freeze_history():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    continuity = InProcessContinuity((EVENT,), generation_id="generation-1")
    active = inventory()
    first = runner.begin("first")
    evidence = establish_first_cycle_intake(
        runner,
        first,
        continuity,
        current_inventory=lambda: active,
        read_sensor=lambda _: True,
        source_health=lambda: True,
    )
    runner.complete(first, ())
    second = runner.begin("second")
    with pytest.raises(ValueError, match="same cycle barrier"):
        freeze_cycle_history_after_intake(
            runner,
            second,
            evidence,
            continuity,
            declarations(),
            StateTransitionBuffer({}),
            EventOccurrenceBuffer({EVENT: Window(900)}),
        )


def test_process_gap_fails_closed_at_frozen_view():
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    continuity = InProcessContinuity((EVENT,), generation_id="generation-1")
    active = inventory()
    evidence = establish_first_cycle_intake(
        runner,
        lease,
        continuity,
        current_inventory=lambda: active,
        read_sensor=lambda _: True,
        source_health=lambda: True,
    )
    continuity.open_gap("loss", evidence.barrier.when, "process_interruption")
    view = freeze_cycle_history_after_intake(
        runner,
        lease,
        evidence,
        continuity,
        declarations(),
        StateTransitionBuffer({}),
        EventOccurrenceBuffer({EVENT: Window(900)}),
    )
    assert view.reader_for("consumer").read("events") is None


@settings(max_examples=12, deadline=None)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=4), unique=True, max_size=5))
def test_property_each_complete_inventory_anchors_exact_lease(ids):
    runner, _states, _previous, _port, _active, _comparisons = setup()
    lease = runner.begin("fresh")
    continuity = InProcessContinuity((), generation_id="generation-1")
    active = inventory(*ids)
    evidence = establish_first_cycle_intake(
        runner,
        lease,
        continuity,
        current_inventory=lambda: active,
        read_sensor=lambda _: False,
        source_health=lambda: True,
    )
    assert evidence.binding_count == len(ids)
    assert evidence.barrier is runner.capture_after_intake(lease)
    assert continuity.snapshot(evidence.barrier, ()).process_metadata_trustworthy
