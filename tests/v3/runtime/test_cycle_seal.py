"""One coordinator allocator: immutable intake, final seal and complete SQL input."""

from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from sqlite3 import connect

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.state_acceptance import CompletedCycleBoundary
from custom_components.heima.v3.runtime.state_producers import InactiveProducerGeneration
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    compose_loss_free_cycle,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.runtime.test_state_acceptance import NEXT, WHEN, accept, generation, setup


def event(c, cycle, value="same"):
    # Shape fixture for an independent future event owner; this does not implement
    # its source admission or append-once policy. Allocate only after construction.
    fact = build_house_fact(
        fact_type="test.event",
        value=value,
        where=Location("casa"),
        when=cycle.when,
        source=FactSource("system", "test.owner", None, None, None, "heima", cycle.correlation_id),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, c.allocate_order(cycle), "event")


def state(c, cycle, port, value):
    transition = accept(c, cycle, port, value=value)
    return (
        None
        if transition is None
        else prepare_pending_fact(transition.fact, transition.order, "state")
    )


def test_intake_stays_frozen_while_late_state_and_event_append_then_complete():
    c, _, port, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    first = state(c, cycle, port, "on")
    intake = c.capture_input_barrier(cycle)
    assert intake == CycleInputBarrier(cycle.cycle_id, WHEN, 1)
    late = event(c, cycle)
    final_state = state(c, cycle, port, "off")
    assert c.capture_input_barrier(cycle) is intake
    completed = c.complete_cycle(cycle)
    assert completed.input_barrier is intake
    assert completed.max_append_ordinal == 3
    assert intake.max_append_ordinal == 1
    assert [i.candidate.order.ordinal for i in (first, late, final_state)] == [1, 2, 3]
    for action in (c.allocate_order, c.capture_input_barrier, c.complete_cycle, c.end_cycle):
        with pytest.raises(RuntimeError):
            action(cycle)
    with pytest.raises(RuntimeError):
        state(c, cycle, port, "on")


@pytest.mark.parametrize("count", [0, 1, 3])
def test_empty_and_nonempty_cycle_composition_persists_full_boundary(tmp_path, count):
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    intake = c.capture_input_barrier(cycle)
    items = tuple(event(c, cycle) for _ in range(count))
    completed = c.complete_cycle(cycle)
    operation = compose_loss_free_cycle("run", completed, items, completed_at=NEXT)
    assert operation.items is items
    assert operation.marker.completed_at == NEXT
    assert completed.input_barrier.max_append_ordinal == 0
    assert completed.max_append_ordinal == count
    path = tmp_path / "complete.db"
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        db.run(prepare_cycle_batch_schema)
        assert db.run(operation).inserted
        assert db.run(operation).inserted is False
    finally:
        db.close()
    with closing(connect(path, autocommit=True)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM cycle_facts_v1").fetchone() == (count,)
        assert connection.execute(
            "SELECT cycle_id,completed_at FROM cycle_commit_markers_v1"
        ).fetchone() == (cycle.cycle_id, NEXT)
    assert completed.input_barrier is intake


def test_completing_without_captured_intake_rejects_and_does_not_close_cycle():
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    with pytest.raises(RuntimeError):
        c.complete_cycle(cycle)
    assert c.allocate_order(cycle).ordinal == 1
    assert c.capture_input_barrier(cycle).max_append_ordinal == 1
    assert c.complete_cycle(cycle).max_append_ordinal == 1


@pytest.mark.parametrize("captured", [False, True])
def test_abort_returns_no_completion_and_next_cycle_has_new_intake(captured):
    c, _, _, _ = setup()
    old = c.begin_cycle(WHEN, "origin")
    c.allocate_order(old)
    if captured:
        c.capture_input_barrier(old)
    assert c.end_cycle(old) is None
    with pytest.raises(RuntimeError):
        c.complete_cycle(old)
    new = c.begin_cycle(NEXT, "next")
    intake = c.capture_input_barrier(new)
    assert intake.cycle_id != old.cycle_id and intake.when == NEXT
    assert intake.max_append_ordinal == 0
    assert c.complete_cycle(new).max_append_ordinal == 0


@pytest.mark.parametrize("action", ["capture_input_barrier", "complete_cycle"])
def test_foreign_cycle_cannot_capture_or_complete(action):
    c, _, _, _ = setup()
    other, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    foreign = other.begin_cycle(WHEN, "origin")
    with pytest.raises(RuntimeError):
        getattr(c, action)(foreign)
    c.capture_input_barrier(cycle)
    assert c.complete_cycle(cycle).max_append_ordinal == 0


@pytest.mark.parametrize("action", ["capture_input_barrier", "complete_cycle"])
def test_generation_change_cannot_certify_completion_but_cleanup_still_works(action):
    c, active, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    c.capture_input_barrier(cycle)
    active["value"] = generation("new")
    with pytest.raises(InactiveProducerGeneration):
        getattr(c, action)(cycle)
    assert c.end_cycle(cycle) is None
    next_cycle = c.begin_cycle(NEXT, "next")
    assert c.capture_input_barrier(next_cycle).max_append_ordinal == 0
    c.complete_cycle(next_cycle)


@pytest.mark.parametrize("action", ["capture_input_barrier", "complete_cycle"])
def test_capture_and_completion_reject_reentry_during_generation_read(action):
    c, active, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    c.capture_input_barrier(cycle)
    seen = []

    def reader():
        with pytest.raises(RuntimeError):
            getattr(c, action)(cycle)
        seen.append(True)
        return active["value"]

    c._read_active = reader
    getattr(c, action)(cycle)
    assert seen == [True]


def test_records_are_frozen_slotted_and_completion_is_factory_only():
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    intake = c.capture_input_barrier(cycle)
    complete = c.complete_cycle(cycle)
    assert not hasattr(intake, "__dict__") and not hasattr(complete, "__dict__")
    with pytest.raises(FrozenInstanceError):
        intake.max_append_ordinal = 1
    with pytest.raises(FrozenInstanceError):
        complete.max_append_ordinal = 1
    with pytest.raises(TypeError):
        CompletedCycleBoundary()
    assert intake.projection().value == {
        "cycle_id": cycle.cycle_id,
        "when": WHEN,
        "max_append_ordinal": 0,
    }


@pytest.mark.parametrize(
    "field,bad,error",
    [
        ("cycle_id", True, TypeError),
        ("cycle_id", 2**53, ValueError),
        ("max_append_ordinal", True, TypeError),
        ("max_append_ordinal", -1, ValueError),
        ("max_append_ordinal", 2**53, ValueError),
        ("when", "bad", ValueError),
    ],
)
def test_barrier_rejects_malformed_metadata(field, bad, error):
    with pytest.raises(error):
        replace(CycleInputBarrier(1, WHEN, 0), **{field: bad})


@pytest.mark.parametrize(
    "problem", ["missing", "shifted", "wrong_when", "wrong_cycle", "intake_only"]
)
def test_composition_rejects_partial_or_mismatched_items_before_sql(problem):
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    intake = c.capture_input_barrier(cycle)
    items = (event(c, cycle), event(c, cycle))
    complete = c.complete_cycle(cycle)
    if problem == "missing":
        items = items[:1]
    elif problem == "shifted":
        items = tuple(
            prepare_pending_fact(i.fact, type(i.candidate.order)(cycle.cycle_id, n + 2), "event")
            for n, i in enumerate(items)
        )
    elif problem in ("wrong_when", "wrong_cycle"):
        other, _, _, _ = setup(last_cycle_id=cycle.cycle_id if problem == "wrong_cycle" else 0)
        other_cycle = other.begin_cycle(NEXT, "other")
        items = (event(other, other_cycle), event(other, other_cycle))
    else:
        complete = intake
    with pytest.raises((TypeError, ValueError)):
        compose_loss_free_cycle("run", complete, items, completed_at=NEXT)


def test_allocated_but_unpublished_append_cannot_produce_loss_free_sql():
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    c.capture_input_barrier(cycle)
    c.allocate_order(cycle)
    complete = c.complete_cycle(cycle)
    with pytest.raises(ValueError):
        compose_loss_free_cycle("run", complete, (), completed_at=NEXT)


@pytest.mark.parametrize(
    "field,value,error",
    [
        ("input_barrier", None, TypeError),
        ("max_append_ordinal", True, TypeError),
        ("max_append_ordinal", 0, ValueError),
    ],
)
def test_reconstructed_invalid_completion_rejects(field, value, error):
    # Defensive internal boundary validation; no public authority comes from a shape.
    forged = object.__new__(CompletedCycleBoundary)
    object.__setattr__(forged, "input_barrier", CycleInputBarrier(1, WHEN, 1))
    object.__setattr__(forged, "max_append_ordinal", 1)
    object.__setattr__(forged, field, value)
    with pytest.raises(error):
        compose_loss_free_cycle("run", forged, (), completed_at=NEXT)


@given(
    st.lists(st.tuples(st.booleans(), st.sampled_from(["on", "off"])), max_size=30),
    st.integers(min_value=0, max_value=30),
)
@settings(max_examples=65, deadline=None)
def test_generated_late_appends_are_all_required_by_final_boundary(actions, split):
    c, _, port, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    prepared = []
    cut = min(split, len(actions))
    intake = None
    for n, (is_event, value) in enumerate(actions):
        if n == cut:
            intake = c.capture_input_barrier(cycle)
        result = event(c, cycle, value) if is_event else state(c, cycle, port, value)
        if result is not None:
            prepared.append(result)
    if intake is None:
        intake = c.capture_input_barrier(cycle)
    completed = c.complete_cycle(cycle)
    assert completed.max_append_ordinal == len(prepared)
    assert completed.input_barrier is intake
    assert intake.max_append_ordinal <= completed.max_append_ordinal
    items = tuple(prepared)
    operation = compose_loss_free_cycle("run", completed, items, completed_at=NEXT)
    assert operation.items is items
    assert [i.candidate.order.ordinal for i in items] == list(range(1, len(items) + 1))
    if items:
        with pytest.raises(ValueError):
            compose_loss_free_cycle("run", completed, items[:-1], completed_at=NEXT)


def test_successful_completion_resets_intake_for_next_cycle_without_changing_old_boundary():
    c, _, _, _ = setup()
    old = c.begin_cycle(WHEN, "origin")
    c.allocate_order(old)
    intake = c.capture_input_barrier(old)
    completed = c.complete_cycle(old)
    new = c.begin_cycle(NEXT, "next")
    fresh = c.capture_input_barrier(new)
    assert fresh is not intake and fresh.cycle_id == new.cycle_id
    assert fresh.when == NEXT and fresh.max_append_ordinal == 0
    assert completed.input_barrier is intake and completed.max_append_ordinal == 1
    assert c.complete_cycle(new).max_append_ordinal == 0


def test_unrepresentable_final_ordinal_does_not_close_or_certify_cycle():
    c, _, _, _ = setup()
    cycle = c.begin_cycle(WHEN, "origin")
    c.capture_input_barrier(cycle)
    c._ordinal = 2**53
    with pytest.raises(ValueError):
        c.complete_cycle(cycle)
    # A validation failure is not a completion; explicit abort still owns context.
    assert c.end_cycle(cycle) is None
