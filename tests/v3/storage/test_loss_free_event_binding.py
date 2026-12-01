"""Exact event ingress through the real loss-free queue and SQLite cycle."""

import sqlite3
from functools import partial

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import prepare_state_producer_generation
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.loss_free_cycle_owner import LossFreeCycleOwner
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

NOW = EvidenceInstant("2026-10-26T10:00:00.000000+00:00")
DONE = EvidenceInstant("2026-10-26T10:00:00.000001+00:00")
CASA = Location("casa")
ROOM = Location("room", room_id="living")
STREAM = EventBufferStream("actuator.manual_control", CASA)
OWNER = "layer0.manual_control_ingress"


def _setup(path):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    composition = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(EventProducerDeclaration(STREAM.fact_type, CASA, OWNER),),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    manifest = ComposedGenerationManifest(
        "g1",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        NOW,
    )
    generation = prepare_state_producer_generation(manifest, composition, ())
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    cycle = coordinator.begin_cycle(NOW, "origin")
    queue = FactRetryQueue(
        (LossStreamBinding("event.manual", "event", STREAM.fact_type, CASA),),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000,
    )
    inventory = AccountingInventory()
    owner = LossFreeCycleOwner(queue, inventory, host, run_id="run", cycle_id=cycle.cycle_id)
    diagnostics = ProducerDiagnosticLedger()
    buffer = EventOccurrenceBuffer({STREAM: Window(900)})
    continuity = InProcessContinuity((STREAM,), generation_id="g1")
    port = owner.bind_event_ingress(
        cycle=cycle,
        coordinator=coordinator,
        claims=EventClaimAdmission(composition, diagnostics),
        buffer=buffer,
        continuity=continuity,
        producer_id=OWNER,
    )
    return owner, port, queue, inventory, host, coordinator, cycle, buffer, diagnostics, continuity


def _fact(*, where=CASA):
    return build_house_fact(
        fact_type=STREAM.fact_type,
        value={"code": "ok"},
        where=where,
        when=NOW,
        source=FactSource("system", OWNER, correlation_id="origin"),
        confidence=1,
    ).fact


@pytest.mark.asyncio
async def test_claimed_repeated_events_reach_one_ordered_sqlite_cycle(tmp_path):
    path = tmp_path / "events.sqlite3"
    owner, port, queue, inventory, host, coordinator, cycle, buffer, _, continuity = _setup(path)
    try:
        async with host.exclusive():
            assert port.admit(_fact())
            assert port.admit(_fact())
            assert tuple(item.candidate.order for item in buffer.records(STREAM)) == (
                AppendOrder(1, 1),
                AppendOrder(1, 2),
            )
            assert continuity.snapshot(
                CycleInputBarrier(cycle.cycle_id, NOW, 2), (STREAM,)
            ).stream_metadata_trustworthy[STREAM]
            coordinator.capture_input_barrier(cycle)
            owner.seal(coordinator.complete_cycle(cycle), completed_at=DONE)
            attempt = owner.dispatch()
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle(attempt, completion)
            assert queue.pending_orders == ()
            assert inventory.through_sequence == 3
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
                ).fetchall() == [(1, "event"), (2, "event")]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_undeclared_location_diagnosed_before_loss_free_order(tmp_path):
    owner, port, queue, inventory, host, coordinator, cycle, buffer, diagnostics, continuity = (
        _setup(tmp_path / "undeclared.sqlite3")
    )
    try:
        assert not port.admit(_fact(where=ROOM))
        assert diagnostics.snapshot()[(OWNER, "event_claim_violation")].count == 1
        assert buffer.records(STREAM) == ()
        assert queue.pending_orders == ()
        assert inventory.through_sequence == 0
        assert continuity.snapshot(
            CycleInputBarrier(cycle.cycle_id, NOW, 0), (STREAM,)
        ).stream_metadata_trustworthy[STREAM]
        assert port.admit(_fact())
        assert queue.pending_orders == (AppendOrder(1, 1),)
    finally:
        coordinator.end_cycle(cycle)
        await host.aclose()


@pytest.mark.asyncio
async def test_binding_wrong_cycle_refused_before_event_port_exists(tmp_path):
    owner, _, _, inventory, host, coordinator, cycle, buffer, diagnostics, continuity = _setup(
        tmp_path / "wrong.sqlite3"
    )
    try:
        other = LossFreeCycleOwner(
            FactRetryQueue(
                (LossStreamBinding("event.health", "event", "system.health", CASA),),
                capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000,
            ),
            inventory,
            host,
            run_id="run",
            cycle_id=cycle.cycle_id + 1,
        )
        with pytest.raises(ValueError, match="share one cycle"):
            other.bind_event_ingress(
                cycle=cycle,
                coordinator=coordinator,
                claims=EventClaimAdmission(cycle.generation.composition, diagnostics),
                buffer=buffer,
                continuity=continuity,
                producer_id=OWNER,
            )
        assert inventory.through_sequence == 0
    finally:
        coordinator.end_cycle(cycle)
        await host.aclose()


@pytest.mark.asyncio
async def test_binding_blocked_owner_refused_before_event_port_exists(tmp_path):
    owner, _, _, inventory, host, coordinator, cycle, buffer, diagnostics, continuity = _setup(
        tmp_path / "blocked.sqlite3"
    )
    try:
        with pytest.raises(ValueError, match="event semantics"):
            owner.admit_prepared_event(
                prepare_pending_fact(_fact(), AppendOrder(cycle.cycle_id, 1), "state")
            )
        with pytest.raises(RuntimeError, match="blocked or closed"):
            owner.bind_event_ingress(
                cycle=cycle,
                coordinator=coordinator,
                claims=EventClaimAdmission(cycle.generation.composition, diagnostics),
                buffer=buffer,
                continuity=continuity,
                producer_id=OWNER,
            )
        assert inventory.through_sequence == 0
    finally:
        coordinator.end_cycle(cycle)
        await host.aclose()


@pytest.mark.asyncio
async def test_delivery_failure_invalidates_exact_stream_continuity(tmp_path):
    owner, port, queue, _, host, coordinator, cycle, buffer, _, continuity = _setup(
        tmp_path / "delivery-failure.sqlite3"
    )
    try:
        barrier = CycleInputBarrier(cycle.cycle_id, NOW, 0)
        assert continuity.snapshot(barrier, (STREAM,)).stream_metadata_trustworthy[STREAM]
        with pytest.raises(ValueError, match="event semantics"):
            owner.admit_prepared_event(
                prepare_pending_fact(_fact(), AppendOrder(cycle.cycle_id, 1), "state")
            )
        with pytest.raises(RuntimeError, match="blocked or closed"):
            port.admit(_fact())
        assert not continuity.snapshot(barrier, (STREAM,)).stream_metadata_trustworthy[STREAM]
        assert len(buffer.records(STREAM)) == 1
        assert queue.pending_orders == ()
        with pytest.raises(RuntimeError, match="blocked"):
            port.admit(_fact())
    finally:
        coordinator.end_cycle(cycle)
        await host.aclose()


@pytest.mark.asyncio
async def test_failed_event_absent_from_continuity_inventory_invalidates_process(tmp_path):
    owner, _, _, _, host, coordinator, cycle, buffer, diagnostics, _ = _setup(
        tmp_path / "missing-continuity-stream.sqlite3"
    )
    continuity = InProcessContinuity((), generation_id="g1")
    port = owner.bind_event_ingress(
        cycle=cycle,
        coordinator=coordinator,
        claims=EventClaimAdmission(cycle.generation.composition, diagnostics),
        buffer=buffer,
        continuity=continuity,
        producer_id=OWNER,
    )
    try:
        with pytest.raises(ValueError, match="event semantics"):
            owner.admit_prepared_event(
                prepare_pending_fact(_fact(), AppendOrder(cycle.cycle_id, 1), "state")
            )
        with pytest.raises(RuntimeError, match="blocked or closed"):
            port.admit(_fact())
        assert not continuity.snapshot(
            CycleInputBarrier(cycle.cycle_id, NOW, 0), ()
        ).process_metadata_trustworthy
    finally:
        coordinator.end_cycle(cycle)
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=8, deadline=None)
@given(count=st.integers(min_value=1, max_value=6))
async def test_property_every_distinct_occurrence_keeps_one_queue_order(count):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="heima-v3-event-binding-") as directory:
        owner, port, queue, _, host, coordinator, cycle, buffer, _, _ = _setup(
            Path(directory) / "events.sqlite3"
        )
        try:
            for _ in range(count):
                assert port.admit(_fact())
            assert queue.pending_orders == tuple(AppendOrder(1, i) for i in range(1, count + 1))
            assert len(buffer.records(STREAM)) == count
        finally:
            coordinator.end_cycle(cycle)
            await host.aclose()
