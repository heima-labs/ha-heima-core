"""Layer 0 §4.1 event occurrence retention."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

ANCHOR = datetime(2026, 10, 26, tzinfo=UTC)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")
ROOM = Location("room", room_id="a")
OTHER = Location("room", room_id="b")
KEY = EventBufferStream("actuator.manual_control", ROOM)
OTHER_KEY = EventBufferStream("actuator.manual_control", OTHER)


def at(seconds: int = 0, micros: int = 0) -> EvidenceInstant:
    return format_instant(ANCHOR + timedelta(seconds=seconds, microseconds=micros))


def event(
    seconds: int = 0,
    *,
    micros: int = 0,
    cycle: int = 1,
    ordinal: int = 1,
    where: Location = ROOM,
    fact_type: str = "actuator.manual_control",
):
    fact = build_house_fact(
        fact_type=fact_type,
        where=where,
        value="manual",
        when=at(seconds, micros),
        source=SOURCE,
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), "event")


def test_reconfigure_keeps_unchanged_history_takes_new_horizon_and_global_order():
    added = EventBufferStream("actuator.manual_control", Location("room", room_id="c"))
    buffer = EventOccurrenceBuffer({KEY: Window(3600), OTHER_KEY: Window(900)})
    old, removed = event(), event(where=OTHER, ordinal=2)
    buffer.append(old)
    buffer.append(removed)
    buffer.reconfigure({KEY: Window(900), added: Window(1200)})
    assert buffer.records(KEY) == (old,)
    assert buffer.effective_horizon(KEY) == Window(900)
    assert buffer.records(added) == ()
    assert buffer.effective_horizon(added) == Window(1200)
    with pytest.raises(KeyError):
        buffer.records(OTHER_KEY)
    new = event(where=added.where, ordinal=3)
    with pytest.raises(ValueError, match="order"):
        buffer.append(event(where=added.where, ordinal=2))
    buffer.append(new)
    assert buffer.records(added) == (new,)


def test_reconfigure_keeps_maintenance_clock():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    buffer.maintain(at(10))
    buffer.reconfigure({OTHER_KEY: Window(1)})
    with pytest.raises(ValueError, match="maintenance"):
        buffer.append(event(9, where=OTHER))


@pytest.mark.parametrize(
    ("declared", "expected"),
    [(0.0000001, 900), (899.999999, 900), (900, 900), (900.000001, 900.000001), (3600, 3600)],
)
def test_effective_horizon_has_default_floor(declared, expected):
    buffer = EventOccurrenceBuffer({KEY: Window(declared)})
    assert buffer.effective_horizon(KEY) == Window(expected)
    assert buffer.records(KEY) == ()


def test_repeated_equal_time_events_preserve_append_order_and_snapshot():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    records = tuple(event(ordinal=n) for n in (1, 2, 3))
    for record in records:
        buffer.append(record)
    snapshot = buffer.records(KEY)
    assert snapshot == records
    assert all(a is b for a, b in zip(snapshot, records, strict=True))
    assert buffer.maintain(at(900)) == 3
    assert buffer.records(KEY) == ()
    assert snapshot == records


@pytest.mark.parametrize(("micros", "removed"), [(-1, 0), (0, 1), (1, 1)])
def test_open_start_boundary(micros, removed):
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    record = event()
    buffer.append(record)
    assert buffer.maintain(at(900, micros)) == removed
    assert buffer.records(KEY) == (() if removed else (record,))


def test_streams_are_exact_and_have_independent_horizons():
    buffer = EventOccurrenceBuffer({KEY: Window(3600), OTHER_KEY: Window(1)})
    a, b = event(), event(where=OTHER, ordinal=2)
    buffer.append(a)
    buffer.append(b)
    assert buffer.maintain(at(1000)) == 1
    assert buffer.records(KEY) == (a,)
    assert buffer.records(OTHER_KEY) == ()
    assert buffer.maintain(at(3600)) == 1
    assert buffer.records(KEY) == ()


def test_maintenance_is_explicit_and_append_after_it_obeys_clock():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    a = event()
    buffer.append(a)
    assert buffer.records(KEY) == (a,)
    assert buffer.maintain(at(1000)) == 1
    with pytest.raises(ValueError):
        buffer.append(event(999, cycle=2))
    b = event(1000, cycle=2)
    buffer.append(b)
    assert buffer.records(KEY) == (b,)
    with pytest.raises(ValueError):
        buffer.maintain(at(999))


@pytest.mark.parametrize(
    "bad",
    [
        event(),
        event(cycle=0, ordinal=2),
        event(micros=-1, ordinal=2),
        event(cycle=2),
        event(cycle=2, micros=-1),
    ],
)
def test_invalid_order_or_cycle_time_is_transactional(bad):
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    a = event()
    buffer.append(a)
    with pytest.raises(ValueError):
        buffer.append(bad)
    b = event(1, cycle=2)
    buffer.append(b)
    assert buffer.records(KEY) == (a, b)


def test_unregistered_or_non_event_rejected_without_append():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    with pytest.raises(KeyError):
        buffer.append(event(where=OTHER))
    with pytest.raises(KeyError):
        buffer.records(OTHER_KEY)
    fact = event().fact
    with pytest.raises(ValueError):
        buffer.append(prepare_pending_fact(fact, AppendOrder(1, 1), "state"))
    assert buffer.records(KEY) == ()


def test_same_cycle_events_keep_distinct_increasing_instants():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    earlier, later = event(), event(micros=1, ordinal=2)
    buffer.append(earlier)
    buffer.append(later)
    assert buffer.records(KEY) == (earlier, later)


@pytest.mark.parametrize("horizons", [{"wrong": Window(900)}, {KEY: 900}])
def test_invalid_horizon_inventory_rejected(horizons):
    with pytest.raises(TypeError):
        EventOccurrenceBuffer(horizons)


def test_horizon_inventory_is_owned_and_empty_inventory_valid():
    declarations = {KEY: Window(3600)}
    buffer = EventOccurrenceBuffer(declarations)
    declarations.clear()
    assert buffer.effective_horizon(KEY) == Window(3600)
    assert EventOccurrenceBuffer({}).maintain(at()) == 0


@settings(deadline=None)
@given(
    st.lists(st.integers(0, 10000), min_size=1, max_size=30, unique=True),
    st.integers(0, 10000),
    st.sampled_from([900, 3600]),
)
def test_generated_retention_is_exact_open_window(times, elapsed, horizon):
    ordered_times = sorted(times)
    records = tuple(event(second, cycle=index + 1) for index, second in enumerate(ordered_times))
    buffer = EventOccurrenceBuffer({KEY: Window(horizon)})
    for record in records:
        buffer.append(record)
    now = at(max(times) + elapsed)
    removed = buffer.maintain(now)
    expected = tuple(
        record for record in records if record.fact.when > at(max(times) + elapsed - horizon)
    )
    assert buffer.records(KEY) == expected
    assert removed == len(records) - len(expected)
    assert buffer.maintain(now) == 0


def test_reconfigure_extends_an_unchanged_stream_horizon_without_losing_history():
    buffer = EventOccurrenceBuffer({KEY: Window(900)})
    old = event()
    buffer.append(old)
    buffer.reconfigure({KEY: Window(7200)})
    assert buffer.effective_horizon(KEY) == Window(7200)
    assert buffer.records(KEY) == (old,)
