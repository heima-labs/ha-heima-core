"""A2 settlement of an original in-flight fact after later queue eviction."""

import asyncio
import sqlite3
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import custom_components.heima.v3.storage.inflight_eviction_owner as owner_module
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.inflight_eviction_owner import InFlightEvictionOwner
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    baseline_seed_current,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_attempt_batch import QueueAttemptBatchWrite
from custom_components.heima.v3.storage.sqlite_queue_loss import prepare_queue_loss_schema
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

WHERE = Location("casa")
BINDINGS = (LossStreamBinding("state.signal", "state", "signal", WHERE),)
AUDIT_BINDINGS = (
    *BINDINGS,
    LossStreamBinding("event.audit", "event", "audit.event", WHERE),
)
MARKER_BYTES = len(
    CycleCommitMarker(1, EvidenceInstant("2026-10-19T10:00:01.000001+00:00"))
    .projection()
    .canonical_bytes
)


def _pending_fact_orders(queue: FactRetryQueue) -> tuple[AppendOrder, ...]:
    boundaries = {item.candidate.order for item in queue.pending_boundaries}
    return tuple(order for order in queue.pending_orders if order not in boundaries)


def _item(coordinator, cycle, value, *, when=None):
    fact = build_house_fact(
        fact_type="signal",
        value=value,
        where=WHERE,
        when=cycle.when if when is None else when,
        source=FactSource("sensor", "sensor.a", correlation_id="origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, coordinator.allocate_order(cycle), "state")


@pytest.mark.asyncio
async def test_old_seal_accepts_earlier_same_cycle_fact_and_rejects_future_fact(tmp_path):
    barrier = EvidenceInstant("2026-10-19T10:00:01.000000+00:00")
    earlier = EvidenceInstant("2026-10-19T10:00:00.999999+00:00")
    later = EvidenceInstant("2026-10-19T10:00:01.000001+00:00")
    for when, valid in ((earlier, True), (later, False)):
        queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 20_000)
        host = SQLiteWriterHost(
            partial(SQLiteTransactionWriter, tmp_path / f"old-{valid}.sqlite3", busy_timeout_ms=0)
        )
        owner = InFlightEvictionOwner(queue, AccountingInventory(), host, BINDINGS, run_id="run")
        generation = object.__new__(PreparedStateProducerGeneration)
        coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
        cycle = coordinator.begin_cycle(barrier, "origin")
        try:
            owner.admit_old(_item(coordinator, cycle, "value", when=when))
            completed = _complete(coordinator, cycle)
            if valid:
                owner.seal_old(completed, completed_at=later)
            else:
                with pytest.raises(ValueError, match="instant"):
                    owner.seal_old(completed, completed_at=later)
        finally:
            await host.aclose()


def _audit_item(coordinator, cycle, value):
    fact = build_house_fact(
        fact_type="audit.event",
        value=value,
        where=WHERE,
        when=cycle.when,
        source=FactSource("system", "layer0.audit", correlation_id="origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, coordinator.allocate_order(cycle), "event")


def _complete(coordinator, cycle):
    coordinator.capture_input_barrier(cycle)
    return coordinator.complete_cycle(cycle)


def _schema(path):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_retention_marker_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)


@given(st.lists(st.integers(min_value=0, max_value=59), min_size=1, max_size=20))
def test_forgotten_loss_bounds_cover_every_generated_discard_in_either_order(seconds):
    inventory = AccountingInventory()
    bounds = {}
    instants = []
    for ordinal, second in enumerate(seconds, 1):
        when = EvidenceInstant(f"2026-10-19T10:00:{second:02d}.000000+00:00")
        record = owner_module._AcceptedFact(
            AppendOrder(1, ordinal), when, BINDINGS[0], inventory.register("fact"), None, True
        )
        owner_module._extend_lost_bounds(bounds, record)
        instants.append(when)
    assert bounds == {"state.signal": (min(instants), max(instants))}


@pytest.mark.asyncio
async def test_inflight_binding_lookup_stays_bounded_with_many_staged_streams(tmp_path):
    locations = tuple(Location("room", room_id=f"r{index}") for index in range(256))
    bindings = tuple(
        LossStreamBinding(f"state.s{index}", "state", "signal", where)
        for index, where in enumerate(locations)
    )
    queue = FactRetryQueue(bindings, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(
        partial(SQLiteTransactionWriter, tmp_path / "binding-lookup.sqlite3", busy_timeout_ms=0)
    )
    owner = InFlightEvictionOwner(queue, inventory, host, bindings, run_id="run")
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    cycle = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")

    def prepared_at(where):
        fact = build_house_fact(
            fact_type="signal",
            value="reading",
            where=where,
            when=cycle.when,
            source=FactSource("sensor", "sensor.a", correlation_id="origin"),
            confidence=1,
        ).fact
        return prepare_pending_fact(fact, coordinator.allocate_order(cycle), "state")

    original_eq = Location.__eq__
    comparisons = 0

    def counted_eq(self, other):
        nonlocal comparisons
        comparisons += 1
        return original_eq(self, other)

    try:
        last = prepared_at(locations[-1])
        missing = prepared_at(Location("room", room_id="missing"))
        with patch.object(Location, "__eq__", counted_eq):
            assert owner._binding(last) is bindings[-1]
            with pytest.raises(ValueError, match="no staged source binding"):
                owner._binding(missing)
        assert comparisons <= 2
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_long_inflight_outage_drops_unattempted_evicted_fact_records(tmp_path, monkeypatch):
    path = tmp_path / "bounded-inflight.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    first = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    old = _item(coordinator, first, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old.fact.when, old.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old.byte_size + marker_bytes + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run", epoch_id="e")
    original_write = QueueAttemptBatchWrite.__call__
    started, release = Event(), Event()

    def held_old(self, connection):
        started.set()
        if not release.wait(5):
            raise TimeoutError("old write was not released")
        return original_write(self, connection)

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_old)
            owner.admit_old(old)
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            for _ in range(1_000):
                owner.admit_next(_item(coordinator, second, "new"))
            assert len(owner._next_facts) == 1
            assert len(inventory._items) <= 5
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            release.set()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            next_attempt = await owner.dispatch_next()
            completion = await host.wait(next_attempt)
            assert completion.error is None
            owner.settle_next(next_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (2,)
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        release.set()
        if host.active is not None:
            active = host.active
            host.settle(active, await host.wait(active), retained=True)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("old_durable", [False, True])
async def test_inflight_audit_event_has_its_own_written_or_loss_obligation(
    tmp_path, monkeypatch, old_durable
):
    path = tmp_path / "inflight-audit.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    first = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    audit = _audit_item(coordinator, first, "A" * 800)
    marker_bytes = len(
        StreamQueueLoss("event.audit", audit.fact.when, audit.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        AUDIT_BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + audit.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, AUDIT_BINDINGS, run_id="run")
    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    started, release = Event(), Event()
    writes = 0
    runs = 0

    def held_old(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("old audit write was not released")
            if not old_durable:
                raise RuntimeError("old audit failed before COMMIT")
        return original_write(self, connection)

    def lose_old_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if runs == 1 and old_durable:
            self.close()
            raise RuntimeError("old audit receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_old)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_old_receipt)
            owner.admit_old(audit, accounting_kind="audit")
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, second, "new"))
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            release.set()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            followup = await owner.dispatch_next()
            completion = await host.wait(followup)
            assert completion.error is None
            assert completion.value is not None
            assert completion.value.resolutions[0].item.kind == "audit"
            assert completion.value.resolutions[0].outcome == (
                "written" if old_durable else "loss_declared"
            )
            owner.settle_next(followup, completion)
            assert all(entry.outcome == "accounted" for entry in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1,)
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (
                    2 if old_durable else 1,
                )
    finally:
        release.set()
        if host.active is not None:
            active = host.active
            host.settle(active, await host.wait(active), retained=True)
        await host.aclose()


@pytest.mark.asyncio
async def test_later_audit_event_is_accounted_independently_of_old_fact(tmp_path):
    path = tmp_path / "later-audit.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(AUDIT_BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, AUDIT_BINDINGS, run_id="run")
    try:
        async with host.exclusive():
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "first"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_audit_item(coordinator, second, "decision"), accounting_kind="audit")
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            attempt = await owner.dispatch_next()
            completion = await host.wait(attempt)
            assert completion.value is not None
            assert [(entry.item.kind, entry.outcome) for entry in completion.value.resolutions] == [
                ("audit", "written"),
                ("continuity", "written"),
            ]
            owner.settle_next(attempt, completion)
            assert queue.pending_orders == ()
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12)
@given(st.integers(min_value=1, max_value=5))
async def test_generated_old_cycle_audit_events_keep_all_append_obligations(count):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "audit-sequence.sqlite3"
        _schema(path)
        generation = object.__new__(PreparedStateProducerGeneration)
        coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
        queue = FactRetryQueue(AUDIT_BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
        inventory = AccountingInventory()
        host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
        owner = InFlightEvictionOwner(queue, inventory, host, AUDIT_BINDINGS, run_id="run")
        try:
            async with host.exclusive():
                cycle = coordinator.begin_cycle(
                    EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
                )
                for ordinal in range(count):
                    owner.admit_old(
                        _audit_item(coordinator, cycle, {"event": ordinal}),
                        accounting_kind="audit",
                    )
                owner.seal_old(
                    _complete(coordinator, cycle),
                    completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
                )
                attempt = owner.dispatch_old()
                completion = await host.wait(attempt)
                assert completion.value is not None
                assert [entry.item.kind for entry in completion.value.resolutions] == [
                    *(["audit"] * count),
                    "continuity",
                ]
                owner.settle_old(attempt, completion)
                assert queue.pending_orders == ()
                with sqlite3.connect(path) as connection:
                    assert connection.execute(
                        "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
                    ).fetchall() == [(ordinal, "event") for ordinal in range(1, count + 1)]
        finally:
            await host.aclose()


@pytest.mark.asyncio
async def test_state_fact_cannot_claim_audit_accounting_in_inflight_owner(tmp_path):
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(AUDIT_BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(
        partial(SQLiteTransactionWriter, tmp_path / "invalid-audit.sqlite3", busy_timeout_ms=0)
    )
    owner = InFlightEvictionOwner(queue, inventory, host, AUDIT_BINDINGS, run_id="run")
    cycle = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    try:
        with pytest.raises(ValueError, match="Audit accounting requires an event"):
            owner.admit_old(_item(coordinator, cycle, "state"), accounting_kind="audit")
        assert inventory.through_sequence == 0
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("lost_receipt", [False, True])
async def test_owner_reuses_after_clean_cycle_success_without_overflow(
    tmp_path, monkeypatch, lost_receipt
):
    path = tmp_path / "reusable-owner.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_run = SQLiteTransactionWriter.run
    runs = 0

    def lose_second_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if lost_receipt and runs == 2:
            self.close()
            raise RuntimeError("ordinary receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_second_receipt)
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "first"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            attempt = owner.dispatch_old()
            owner.settle_old(attempt, await host.wait(attempt))
            for cycle_id in (2, 3):
                cycle = coordinator.begin_cycle(
                    EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000000+00:00"),
                    "origin",
                )
                owner.admit_next(_item(coordinator, cycle, str(cycle_id)))
                owner.seal_next(
                    _complete(coordinator, cycle),
                    completed_at=EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000001+00:00"),
                )
                attempt = await owner.dispatch_next()
                completion = await host.wait(attempt)
                owner.settle_next(attempt, completion)
                if cycle_id == 2 and lost_receipt:
                    assert completion.error is not None
                    retry = await owner.dispatch_next()
                    owner.settle_next(retry, await host.wait(retry))
                else:
                    assert completion.error is None
                assert queue.pending_orders == ()
            assert all(entry.outcome == "accounted" for entry in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,), (3,)]
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (3,)
    finally:
        if host.active is not None:
            active = host.active
            host.settle(active, await host.wait(active), retained=True)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("late_loss", [False, True])
async def test_late_loss_free_cycle_does_not_require_acknowledged_prior_loss(
    tmp_path, monkeypatch, late_loss
):
    path = tmp_path / "acknowledged-prior-loss.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    first = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    old = _item(coordinator, first, "X" * 800)
    marker_bytes = len(
        StreamQueueLoss("state.signal", old.fact.when, old.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old.byte_size + marker_bytes + 3 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_write = QueueAttemptBatchWrite.__call__
    started, release = Event(), Event()
    writes = 0

    def held_followup(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            raise RuntimeError("old cycle failed before COMMIT")
        if writes == 2:
            started.set()
            if not release.wait(5):
                raise TimeoutError("follow-up was not released")
        return original_write(self, connection)

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_followup)
            owner.admit_old(old)
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, second, "2"))
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            followup = await owner.dispatch_next()
            assert await asyncio.to_thread(started.wait, 5)
            third = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:03.000000+00:00"), "origin"
            )
            for value in ("Y" * 800, "Z" * 800) if late_loss else ("3",):
                owner.admit_next(_item(coordinator, third, value))
            owner.seal_next(
                _complete(coordinator, third),
                completed_at=EvidenceInstant("2026-10-19T10:00:03.000001+00:00"),
            )
            assert queue.global_loss is None
            release.set()
            first_completion = await host.wait(followup)
            assert first_completion.error is None
            assert first_completion.value is not None
            assert first_completion.value.forgotten_through is None
            owner.settle_next(followup, first_completion)
            assert owner._next_facts
            assert owner._next_write is None
            assert all(order.cycle_id == third.cycle_id for order in owner._next_facts)
            assert bool(owner._lost_by_stream) is late_loss
            assert bool(queue.stream_losses) is late_loss
            later = await owner.dispatch_next()
            later_completion = await host.wait(later)
            assert later_completion.error is None
            assert later_completion.value is not None
            assert (later_completion.value.forgotten_through is not None) is late_loss
            owner.settle_next(later, later_completion)
            assert queue.pending_orders == ()
            assert all(entry.outcome == "accounted" for entry in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (2 if late_loss else 1,)
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,), (3,)]
    finally:
        release.set()
        if host.active is not None:
            active = host.active
            host.settle(active, await host.wait(active), retained=True)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("old_result", ["absent", "exact", "success"])
async def test_evicted_old_fact_uses_probed_durability_for_exact_accounting(
    tmp_path, monkeypatch, old_result
):
    path = tmp_path / "evicted.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    old_done = _complete(coordinator, old_cycle)
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old_fact.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    started, release = Event(), Event()
    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    writes = 0

    def held_first_write(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("held old write was not released")
            if old_result == "absent":
                raise RuntimeError("old write failed before COMMIT")
        return original_write(self, connection)

    first_run = True

    def lose_old_receipt(self, operation):
        nonlocal first_run
        result = original_run(self, operation)
        if first_run and old_result == "exact":
            first_run = False
            self.close()
            raise RuntimeError("old receipt lost after COMMIT")
        first_run = False
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", held_first_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_old_receipt)
            owner.admit_old(old_fact)
            owner.seal_old(
                old_done, completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00")
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            next_cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            new_fact = _item(coordinator, next_cycle, "new")
            owner.admit_next(new_fact)
            owner.seal_next(
                _complete(coordinator, next_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            assert _pending_fact_orders(queue) == (new_fact.candidate.order,)
            release.set()
            old_completion = await host.wait(old_attempt)
            assert (old_completion.error is None) == (old_result == "success")
            owner.settle_old(old_attempt, old_completion)
            assert inventory.ranges()[-1].outcome == "pending"
            next_attempt = await owner.dispatch_next()
            next_completion = await host.wait(next_attempt)
            assert next_completion.error is None
            assert next_completion.value is not None
            old_result_value = (
                old_completion.value if old_result == "success" else next_completion.value
            )
            assert old_result_value is not None
            assert old_result_value.resolutions[0].outcome == (
                "loss_declared" if old_result == "absent" else "written"
            )
            assert _pending_fact_orders(queue) == (new_fact.candidate.order,)
            owner.settle_next(next_attempt, next_completion)
            assert queue.pending_orders == ()
            assert queue.stream_losses == ()
            assert inventory.ranges()[0].outcome == "accounted"
            assert owner._old_batch is None
            assert owner._old_facts == []
            assert owner._next_facts == {}
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_facts_v1 ORDER BY cycle_id"
                ).fetchall() == ([(2,)] if old_result == "absent" else [(1,), (2,)])
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,)]
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1,)
    finally:
        release.set()
        if host.active is not None:
            attempt = host.active
            completion = await host.wait(attempt)
            host.settle(attempt, completion, retained=True)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("old_durable", [False, True])
@pytest.mark.parametrize("followup_result", ["success", "absent", "exact"])
async def test_failed_old_write_reconciles_a_partially_evicted_original_cycle(
    tmp_path, monkeypatch, old_durable, followup_result
):
    path = tmp_path / "partial.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    first = _item(coordinator, old_cycle, "one")
    second = _item(coordinator, old_cycle, "two")
    marker_bytes = len(
        StreamQueueLoss("state.signal", first.fact.when, first.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + 2 * first.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")

    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    writes = 0
    runs = 0

    def old_write(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1 and not old_durable:
            raise RuntimeError("old write failed before COMMIT")
        if writes == 2 and followup_result == "absent":
            raise RuntimeError("follow-up failed before COMMIT")
        return original_write(self, connection)

    def lose_old_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if runs == 1 and old_durable:
            self.close()
            raise RuntimeError("old receipt lost after COMMIT")
        if runs == 3 and followup_result == "exact":
            self.close()
            raise RuntimeError("follow-up receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            owner.admit_old(first)
            owner.admit_old(second)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", old_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_old_receipt)
            old_attempt = owner.dispatch_old()
            next_cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            newer = _item(coordinator, next_cycle, "new")
            owner.admit_next(newer)
            assert _pending_fact_orders(queue) == (second.candidate.order, newer.candidate.order)
            owner.seal_next(
                _complete(coordinator, next_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            old_completion = await host.wait(old_attempt)
            owner.settle_old(old_attempt, old_completion)
            next_attempt = await owner.dispatch_next()
            completion = await host.wait(next_attempt)
            if followup_result != "success":
                assert completion.error is not None
                owner.settle_next(next_attempt, completion)
                next_attempt = await owner.dispatch_next()
                completion = await host.wait(next_attempt)
            assert completion.error is None
            assert completion.value is not None
            assert [resolution.outcome for resolution in completion.value.resolutions[:2]] == (
                ["written", "written"] if old_durable else ["loss_declared", "written"]
            )
            owner.settle_next(next_attempt, completion)
            assert inventory.ranges()[0].outcome == "accounted"
            assert queue.pending_orders == ()
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id, ordinal FROM cycle_facts_v1 ORDER BY cycle_id, ordinal"
                ).fetchall() == ([(1, 1), (1, 2), (2, 1)] if old_durable else [(1, 2), (2, 1)])
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_independent_audit_blocks_inflight_reconciliation(tmp_path, monkeypatch):
    path = tmp_path / "audit.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old_fact.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")

    def fail_old_write(_self, _connection):
        raise RuntimeError("old write failed before COMMIT")

    try:
        async with host.exclusive():
            owner.admit_old(old_fact)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_old_write)
            old_attempt = owner.dispatch_old()
            next_cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            newer = _item(coordinator, next_cycle, "new")
            owner.admit_next(newer)
            owner.seal_next(
                _complete(coordinator, next_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            old_completion = await host.wait(old_attempt)
            owner.settle_old(old_attempt, old_completion)
            inventory.register("audit")
            with pytest.raises(RuntimeError, match="independent obligation"):
                await owner.dispatch_next()
            assert host.active is None
            assert queue.stream_losses
    finally:
        await host.aclose()


@pytest.mark.asyncio
@given(st.integers(min_value=1, max_value=5))
@settings(max_examples=5, deadline=None)
async def test_failed_old_batch_and_any_next_cycle_length_resolve_each_original_once(count):
    with TemporaryDirectory(prefix="heima-a2-inflight-owner-") as directory:
        path = Path(directory) / "inflight.sqlite3"
        _schema(path)
        generation = object.__new__(PreparedStateProducerGeneration)
        coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
        old_cycle = coordinator.begin_cycle(
            EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
        )
        old_fact = _item(coordinator, old_cycle, "old")
        marker_bytes = len(
            StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
            .projection()
            .canonical_bytes
        )
        queue = FactRetryQueue(
            BINDINGS,
            capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
            + old_fact.byte_size
            + marker_bytes
            + 2 * MARKER_BYTES,
        )
        inventory = AccountingInventory()
        host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
        owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
        started, release = Event(), Event()

        def held_fail(_self, _connection):
            started.set()
            if not release.wait(5):
                raise TimeoutError("held old write was not released")
            raise RuntimeError("before COMMIT")

        try:
            async with host.exclusive():
                owner.admit_old(old_fact)
                owner.seal_old(
                    _complete(coordinator, old_cycle),
                    completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
                )
                with patch.object(QueueAttemptBatchWrite, "__call__", held_fail):
                    old_attempt = owner.dispatch_old()
                    assert await asyncio.to_thread(started.wait, 5)
                    next_cycle = coordinator.begin_cycle(
                        EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
                    )
                    next_facts = tuple(
                        _item(coordinator, next_cycle, f"n{i:02d}") for i in range(count)
                    )
                    for fact in next_facts:
                        owner.admit_next(fact)
                    owner.seal_next(
                        _complete(coordinator, next_cycle),
                        completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
                    )
                    assert _pending_fact_orders(queue) == (next_facts[-1].candidate.order,)
                    release.set()
                    old_completion = await host.wait(old_attempt)
                    owner.settle_old(old_attempt, old_completion)
                next_attempt = await owner.dispatch_next()
                completion = await host.wait(next_attempt)
                assert completion.error is None
                assert completion.value is not None
                assert [resolution.outcome for resolution in completion.value.resolutions] == [
                    "loss_declared",
                    "written",
                    "written",
                    "written",
                    "written",
                ]
                assert (completion.value.forgotten_through is not None) == (count > 1)
                owner.settle_next(next_attempt, completion)
                assert inventory.through_sequence == count + 4
                assert inventory.ranges()[0].outcome == "accounted"
                with sqlite3.connect(path) as connection:
                    assert connection.execute(
                        "SELECT cycle_id, ordinal FROM cycle_facts_v1"
                    ).fetchall() == [(2, count)]
                    assert connection.execute(
                        "SELECT count(*) FROM stream_queue_losses_v1"
                    ).fetchone() == (1,)
        finally:
            release.set()
            await host.aclose()


@pytest.mark.asyncio
async def test_cancelled_probe_wait_resumes_same_worker_completion(tmp_path, monkeypatch):
    path = tmp_path / "cancelled-probe.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old_fact.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_probe = owner_module.probe_cycle_batch
    probe_started, release_probe = Event(), Event()

    def fail_old(_self, _connection):
        raise RuntimeError("before COMMIT")

    def held_probe(connection, batch):
        probe_started.set()
        if not release_probe.wait(5):
            raise TimeoutError("held probe was not released")
        return original_probe(connection, batch)

    try:
        async with host.exclusive():
            owner.admit_old(old_fact)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            with patch.object(QueueAttemptBatchWrite, "__call__", fail_old):
                old_attempt = owner.dispatch_old()
                next_cycle = coordinator.begin_cycle(
                    EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
                )
                new_fact = _item(coordinator, next_cycle, "new")
                owner.admit_next(new_fact)
                owner.seal_next(
                    _complete(coordinator, next_cycle),
                    completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
                )
                old_completion = await host.wait(old_attempt)
                owner.settle_old(old_attempt, old_completion)
        monkeypatch.setattr(owner_module, "probe_cycle_batch", held_probe)

        async def cancelled_probe():
            async with host.exclusive():
                await owner.dispatch_next()

        first_waiter = asyncio.create_task(cancelled_probe())
        assert await asyncio.to_thread(probe_started.wait, 5)
        first_waiter.cancel()
        assert _pending_fact_orders(queue) == (new_fact.candidate.order,)
        assert inventory.ranges()[0].outcome == "pending"
        release_probe.set()
        with pytest.raises(asyncio.CancelledError):
            await first_waiter
        assert host.active is None and owner._probe_active is None
        async with host.exclusive():
            followup = await owner.dispatch_next()
            completion = await host.wait(followup)
            assert completion.error is None
            owner.settle_next(followup, completion)
            assert owner._probe_active is None
            assert inventory.ranges()[0].outcome == "accounted"
    finally:
        release_probe.set()
        await host.aclose()


@pytest.mark.asyncio
async def test_inflight_global_baseline_seed_retries_absent_batch_atomically(tmp_path, monkeypatch):
    path = tmp_path / "inflight-baseline-retry.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(
        BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 600 + 2 * MARKER_BYTES
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(
        queue, inventory, host, BINDINGS, run_id="run", epoch_id="epoch-1"
    )
    original_write = QueueAttemptBatchWrite.__call__
    writes = 0

    def fail_first_followup(self, connection):
        nonlocal writes
        writes += 1
        if writes == 2:
            raise RuntimeError("follow-up before COMMIT")
        return original_write(self, connection)

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_first_followup)
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "old"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))

            cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, cycle, "X" * 8000))
            seed_item = _item(coordinator, cycle, "new")
            owner.admit_next(seed_item)
            assert queue.global_loss is not None
            assert _pending_fact_orders(queue) == (seed_item.candidate.order,)
            owner.register_seed(BaselineSeedWrite("epoch-1", queue.global_loss, "run", seed_item))
            owner.seal_next(
                _complete(coordinator, cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            failed = await owner.dispatch_next()
            failed_completion = await host.wait(failed)
            assert failed_completion.error is not None
            owner.settle_next(failed, failed_completion)
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert not baseline_seed_current(connection, fact_identity_key(seed_item.fact))

            retry = await owner.dispatch_next()
            completion = await host.wait(retry)
            assert completion.error is None
            owner.settle_next(retry, completion)
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert baseline_seed_current(connection, fact_identity_key(seed_item.fact))
                assert connection.execute(
                    "SELECT count(*) FROM state_baseline_seeds_v1"
                ).fetchone() == (1,)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_exact_seeded_followup_accepts_later_seed_without_rewriting_prior(
    tmp_path, monkeypatch
):
    path = tmp_path / "exact-seeded-followup.sqlite3"
    _schema(path)
    bindings = (*BINDINGS, LossStreamBinding("state.other", "state", "other", WHERE))
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(
        bindings, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 600 + 2 * MARKER_BYTES
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(
        queue, inventory, host, bindings, run_id="run", epoch_id="epoch-1"
    )
    original_run = SQLiteTransactionWriter.run
    runs = 0

    def lose_seeded_followup_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if runs == 2:
            self.close()
            raise RuntimeError("seeded follow-up receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_seeded_followup_receipt)
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "old"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))

            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, second, "X" * 8000))
            first_seed_item = _item(coordinator, second, "first seed")
            owner.admit_next(first_seed_item)
            marker = queue.global_loss
            assert marker is not None
            owner.register_seed(BaselineSeedWrite("epoch-1", marker, "run", first_seed_item))
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            failed = await owner.dispatch_next()
            failed_completion = await host.wait(failed)
            assert failed_completion.error is not None
            assert failed_completion.outcome == "uncertain"
            owner.settle_next(failed, failed_completion)
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT seed_cycle_id FROM state_baseline_seeds_v1"
                ).fetchone() == (2,)

            queue.publish_capacity(GLOBAL_LOSS_RESERVE_BYTES + 100_000)
            third = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:03.000000+00:00"), "origin"
            )
            other_fact = build_house_fact(
                fact_type="other",
                value="second seed",
                where=WHERE,
                when=third.when,
                source=FactSource("sensor", "sensor.b", correlation_id="origin"),
                confidence=1,
            ).fact
            second_seed_item = prepare_pending_fact(
                other_fact, coordinator.allocate_order(third), "state"
            )
            owner.admit_next(second_seed_item)
            assert queue.global_loss is marker
            owner.register_seed(BaselineSeedWrite("epoch-1", marker, "run", second_seed_item))
            owner.seal_next(
                _complete(coordinator, third),
                completed_at=EvidenceInstant("2026-10-19T10:00:03.000001+00:00"),
            )
            retry = await owner.dispatch_next()
            completion = await host.wait(retry)
            assert completion.error is None
            owner.settle_next(retry, completion)
            assert owner._next_write is None
            assert len(owner._next_markers) == 1
            late = await owner.dispatch_next()
            late_completion = await host.wait(late)
            assert late_completion.error is None
            owner.settle_next(late, late_completion)
            with sqlite3.connect(path) as connection:
                connection.execute("BEGIN")
                assert baseline_seed_current(connection, fact_identity_key(second_seed_item.fact))
                assert connection.execute(
                    "SELECT seed_cycle_id FROM state_baseline_seeds_v1 ORDER BY seed_cycle_id"
                ).fetchall() == [(2,), (3,)]
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,), (3,)]
            assert all(item.outcome == "accounted" for item in inventory.ranges())
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_many_matched_followups_release_exact_predecessor_chains(tmp_path, monkeypatch):
    path = tmp_path / "matched-followup-chain.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_write = QueueAttemptBatchWrite.__call__
    gates = [(Event(), Event()) for _ in range(10)]
    writes = 0

    def hold_each_followup(self, connection):
        nonlocal writes
        writes += 1
        if writes <= len(gates):
            started, release = gates[writes - 1]
            started.set()
            if not release.wait(5):
                raise TimeoutError("follow-up was not released")
        return original_write(self, connection)

    def admit_cycle(cycle_id):
        cycle = coordinator.begin_cycle(
            EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000000+00:00"), "origin"
        )
        item = _item(coordinator, cycle, str(cycle_id))
        owner.admit_next(item)
        owner.seal_next(
            _complete(coordinator, cycle),
            completed_at=EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000001+00:00"),
        )

    try:
        async with host.exclusive():
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "old"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", hold_each_followup)
            admit_cycle(2)
            for index, (started, release) in enumerate(gates):
                attempt = await owner.dispatch_next()
                assert await asyncio.to_thread(started.wait, 5)
                admit_cycle(index + 3)
                release.set()
                completion = await host.wait(attempt)
                assert completion.error is None
                owner.settle_next(attempt, completion)
                assert owner._next_write is None
                assert len(owner._next_markers) == 1
                assert len(owner._next_facts) == 1
            last = await owner.dispatch_next()
            completion = await host.wait(last)
            assert completion.error is None
            owner.settle_next(last, completion)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM cycle_commit_markers_v1"
                ).fetchone() == (12,)
    finally:
        for _started, release in gates:
            release.set()
        await host.aclose()


@pytest.mark.asyncio
async def test_repeated_lost_receipts_settle_exact_prefix_before_later_cycle(tmp_path, monkeypatch):
    path = tmp_path / "exact-prefix-memory.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")

    first = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    owner.admit_old(_item(coordinator, first, "old"))
    owner.seal_old(
        _complete(coordinator, first),
        completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
    )
    async with host.exclusive():
        old_attempt = owner.dispatch_old()
        owner.settle_old(old_attempt, await host.wait(old_attempt))

    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    gates = [(Event(), Event()) for _ in range(5)]
    writes = 0
    write_was_cycle = False

    def hold_cycle_write(self, connection):
        nonlocal writes, write_was_cycle
        writes += 1
        write_was_cycle = True
        started, release = gates[writes - 1]
        started.set()
        if not release.wait(5):
            raise TimeoutError("held cycle write was not released")
        return original_write(self, connection)

    def lose_cycle_receipt(self, operation):
        nonlocal write_was_cycle
        write_was_cycle = False
        result = original_run(self, operation)
        if write_was_cycle:
            self.close()
            raise RuntimeError("cycle receipt lost after COMMIT")
        return result

    def admit_cycle(cycle_id):
        cycle = coordinator.begin_cycle(
            EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000000+00:00"), "origin"
        )
        owner.admit_next(_item(coordinator, cycle, str(cycle_id)))
        owner.seal_next(
            _complete(coordinator, cycle),
            completed_at=EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000001+00:00"),
        )

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", hold_cycle_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_cycle_receipt)
            admit_cycle(2)
            for index, (started, release) in enumerate(gates):
                attempt = await owner.dispatch_next()
                assert await asyncio.to_thread(started.wait, 5)
                if index < len(gates) - 1:
                    admit_cycle(index + 3)
                release.set()
                completion = await host.wait(attempt)
                assert completion.error is not None
                owner.settle_next(attempt, completion)
                exact = await owner.dispatch_next()
                exact_completion = await host.wait(exact)
                assert exact_completion.error is None
                owner.settle_next(exact, exact_completion)
                assert owner._next_write is None
                assert len(owner._next_markers) == (1 if index < len(gates) - 1 else 0)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            assert queue.pending_orders == ()
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(cycle_id,) for cycle_id in range(1, 7)]
    finally:
        for _started, release in gates:
            release.set()
        await host.aclose()


@pytest.mark.asyncio
async def test_exact_prefix_keeps_late_global_loss_pending_until_its_write(tmp_path, monkeypatch):
    path = tmp_path / "exact-prefix-late-loss.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old_fact.byte_size + MARKER_BYTES + 64,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(
        queue, inventory, host, BINDINGS, run_id="run", epoch_id="epoch-1"
    )
    owner.admit_old(old_fact)
    owner.seal_old(
        _complete(coordinator, old_cycle),
        completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
    )
    async with host.exclusive():
        old_attempt = owner.dispatch_old()
        owner.settle_old(old_attempt, await host.wait(old_attempt))

    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    started, release = Event(), Event()
    writes = 0
    runs = 0

    def hold_first_followup(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("held follow-up was not released")
        return original_write(self, connection)

    def lose_first_followup_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if runs == 1:
            self.close()
            raise RuntimeError("follow-up receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", hold_first_followup)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_first_followup_receipt)
            second = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, second, "second"))
            owner.seal_next(
                _complete(coordinator, second),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            first = await owner.dispatch_next()
            assert await asyncio.to_thread(started.wait, 5)
            third = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:03.000000+00:00"), "origin"
            )
            owner.admit_next(_item(coordinator, third, "X" * 8000))
            owner.admit_next(_item(coordinator, third, "third"))
            owner.seal_next(
                _complete(coordinator, third),
                completed_at=EvidenceInstant("2026-10-19T10:00:03.000001+00:00"),
            )
            assert queue.global_loss is not None
            release.set()
            first_completion = await host.wait(first)
            assert first_completion.error is not None
            owner.settle_next(first, first_completion)
            exact = await owner.dispatch_next()
            exact_completion = await host.wait(exact)
            assert exact_completion.error is None
            owner.settle_next(exact, exact_completion)
            assert len(owner._next_markers) == 1
            late = await owner.dispatch_next()
            assert owner._next_write is not None
            assert owner._next_write.attempt.global_loss is queue.global_loss
            late_completion = await host.wait(late)
            assert late_completion.error is None
            owner.settle_next(late, late_completion)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT last_lost_at FROM global_queue_loss_epochs_v1"
                ).fetchone() == (queue.global_loss.last_lost_at,)
    finally:
        release.set()
        await host.aclose()


@pytest.mark.asyncio
async def test_repeated_absent_followups_release_evicted_attempted_facts(tmp_path, monkeypatch):
    path = tmp_path / "repeated-absent-followups.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    first = coordinator.begin_cycle(EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin")
    old = _item(coordinator, first, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old.fact.when, old.fact.when).projection().canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old.byte_size
        + 800
        + marker_bytes
        + 3 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_write = QueueAttemptBatchWrite.__call__
    started = (Event(), Event())
    release = (Event(), Event())
    writes = 0

    def fail_two_followups(self, connection):
        nonlocal writes
        writes += 1
        if writes in (2, 3):
            index = writes - 2
            started[index].set()
            if not release[index].wait(5):
                raise TimeoutError("follow-up was not released")
            raise RuntimeError("follow-up before COMMIT")
        return original_write(self, connection)

    def later_cycle(cycle_id, value):
        cycle = coordinator.begin_cycle(
            EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000000+00:00"), "origin"
        )
        owner.admit_next(_item(coordinator, cycle, value))
        owner.seal_next(
            _complete(coordinator, cycle),
            completed_at=EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000001+00:00"),
        )

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_two_followups)
            owner.admit_old(old)
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))

            later_cycle(2, "X" * 800)
            first_followup = await owner.dispatch_next()
            assert await asyncio.to_thread(started[0].wait, 5)
            later_cycle(3, "Y" * 800)
            release[0].set()
            owner.settle_next(first_followup, await host.wait(first_followup))

            second_followup = await owner.dispatch_next()
            after_first_absent = len(owner._next_facts)
            assert await asyncio.to_thread(started[1].wait, 5)
            later_cycle(4, "Z" * 800)
            release[1].set()
            owner.settle_next(second_followup, await host.wait(second_followup))

            final_followup = await owner.dispatch_next()
            after_second_absent = len(owner._next_facts)
            completion = await host.wait(final_followup)
            assert completion.error is None
            owner.settle_next(final_followup, completion)
            assert (after_first_absent, after_second_absent) == (1, 1)
            assert queue.pending_orders == ()
            assert all(entry.outcome == "accounted" for entry in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,), (3,), (4,)]
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_facts_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (4,)]
    finally:
        for event in release:
            event.set()
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("followup_committed", [False, True])
async def test_uncertain_followup_replays_or_proves_exact_commit(
    tmp_path, monkeypatch, followup_committed
):
    path = tmp_path / "uncertain-followup.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old_fact.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    started, release = Event(), Event()
    writes = 0
    runs = 0

    def fail_selected_write(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("held old write was not released")
            raise RuntimeError("old write before COMMIT")
        if writes == 2 and not followup_committed:
            raise RuntimeError("follow-up before COMMIT")
        return original_write(self, connection)

    def lose_followup_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if followup_committed and runs == 3:
            self.close()
            raise RuntimeError("follow-up receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", fail_selected_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_followup_receipt)
            owner.admit_old(old_fact)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            next_cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            newer = _item(coordinator, next_cycle, "new")
            owner.admit_next(newer)
            owner.seal_next(
                _complete(coordinator, next_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            release.set()
            old_completion = await host.wait(old_attempt)
            owner.settle_old(old_attempt, old_completion)
            first_followup = await owner.dispatch_next()
            uncertain = await host.wait(first_followup)
            assert uncertain.error is not None
            assert uncertain.outcome == "uncertain"
            owner.settle_next(first_followup, uncertain)
            assert inventory.ranges()[0].outcome == "pending"
            assert _pending_fact_orders(queue) == (newer.candidate.order,)
            retry = await owner.dispatch_next()
            completion = await host.wait(retry)
            assert completion.error is None
            assert completion.outcome == (None if followup_committed else "committed")
            owner.settle_next(retry, completion)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            assert queue.pending_orders == ()
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id, ordinal FROM cycle_facts_v1"
                ).fetchall() == [(2, 1)]
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(1,), (2,)]
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1,)
    finally:
        release.set()
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("old_durable", [False, True])
@pytest.mark.parametrize("followup_committed", [False, True])
async def test_global_overflow_reconciles_inflight_old_and_uncertain_followup(
    tmp_path, monkeypatch, old_durable, followup_committed
):
    path = tmp_path / "global-inflight.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    queue = FactRetryQueue(
        BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + old_fact.byte_size + MARKER_BYTES
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(
        queue, inventory, host, BINDINGS, run_id="run", epoch_id="epoch-1"
    )
    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    started, release = Event(), Event()
    writes = 0
    runs = 0

    def selected_write(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("held old writer was not released")
            if not old_durable:
                raise RuntimeError("old write failed before COMMIT")
        if writes == 2 and not followup_committed:
            raise RuntimeError("follow-up failed before COMMIT")
        return original_write(self, connection)

    def lose_selected_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if (runs == 1 and old_durable) or (runs == 3 and followup_committed):
            self.close()
            raise RuntimeError("receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", selected_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_selected_receipt)
            owner.admit_old(old_fact)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            next_cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            oversized = _item(coordinator, next_cycle, "N" * 8000)
            owner.admit_next(oversized)
            retained = _item(coordinator, next_cycle, "new")
            owner.admit_next(retained)
            assert queue.global_loss is not None
            assert old_fact.candidate.order not in queue.pending_orders
            owner.seal_next(
                _complete(coordinator, next_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            assert owner._old_boundary is not None
            assert owner._old_boundary.marker.cycle_id in owner._lost_boundaries
            assert all(boundary.marker.cycle_id != 1 for boundary in queue.pending_boundaries)
            release.set()
            old_completion = await host.wait(old_attempt)
            assert old_completion.error is not None
            owner.settle_old(old_attempt, old_completion)
            next_attempt = await owner.dispatch_next()
            completion = await host.wait(next_attempt)
            assert completion.error is not None
            owner.settle_next(next_attempt, completion)
            retry = await owner.dispatch_next()
            completion = await host.wait(retry)
            assert completion.error is None
            assert completion.value is not None
            assert [entry.outcome for entry in completion.value.resolutions[:2]] == [
                "written" if old_durable else "loss_declared",
                "written" if old_durable else "loss_declared",
            ]
            assert completion.value.forgotten_through == 3
            assert completion.value.resolutions[2].outcome == "written"
            assert completion.value.resolutions[3].outcome == "written"
            owner.settle_next(retry, completion)
            assert queue.global_loss is not None
            assert inventory.ranges()[0].outcome == "accounted"
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
                assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (
                    2 if old_durable else 1,
                )
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == ([(1,), (2,)] if old_durable else [(2,)])
    finally:
        release.set()
        if host.active is not None:
            active = host.active
            result = await host.wait(active)
            host.settle(active, result, retained=True)
        await host.aclose()


@pytest.mark.asyncio
async def test_many_completed_cycles_persist_each_retained_fact_and_marker(tmp_path):
    path = tmp_path / "many-retained-cycles.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 1_000_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")

    class CountedFacts(dict):
        value_scans = 0

        def values(self):
            self.value_scans += 1
            return super().values()

    def instant(cycle_id, micros):
        minute, second = divmod(cycle_id, 60)
        return EvidenceInstant(f"2026-10-19T10:{minute:02d}:{second:02d}.{micros:06d}+00:00")

    try:
        async with host.exclusive():
            first = coordinator.begin_cycle(instant(1, 0), "origin")
            owner.admit_old(_item(coordinator, first, "v1"))
            owner.seal_old(_complete(coordinator, first), completed_at=instant(1, 1))
            old_attempt = owner.dispatch_old()
            owner.settle_old(old_attempt, await host.wait(old_attempt))
            owner._next_facts = CountedFacts()

            for cycle_id in range(2, 102):
                cycle = coordinator.begin_cycle(instant(cycle_id, 0), "origin")
                owner.admit_next(_item(coordinator, cycle, f"v{cycle_id}"))
                owner.seal_next(_complete(coordinator, cycle), completed_at=instant(cycle_id, 1))
            assert owner._next_facts.value_scans == 0

            attempt = await owner.dispatch_next()
            completion = await host.wait(attempt)
            assert completion.error is None
            owner.settle_next(attempt, completion)
            assert queue.pending_orders == ()
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id, ordinal FROM cycle_facts_v1 ORDER BY cycle_id"
                ).fetchall() == [(cycle_id, 1) for cycle_id in range(1, 102)]
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [(cycle_id,) for cycle_id in range(1, 102)]
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong_position", [0, 1])
async def test_next_cycle_rejects_wrong_fact_instant(tmp_path, wrong_position):
    path = tmp_path / "wrong-cycle-instant.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    try:
        async with host.exclusive():
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "old"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            attempt = owner.dispatch_old()
            owner.settle_old(attempt, await host.wait(attempt))

            cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            for index in range(wrong_position + 1):
                when = (
                    EvidenceInstant("2026-10-19T10:00:03.000000+00:00")
                    if index == wrong_position
                    else cycle.when
                )
                fact = build_house_fact(
                    fact_type="signal",
                    value=f"v{index}",
                    where=WHERE,
                    when=when,
                    source=FactSource("sensor", "sensor.a", correlation_id="origin"),
                    confidence=1,
                ).fact
                prepared = prepare_pending_fact(fact, coordinator.allocate_order(cycle), "state")
                owner.admit_next(prepared)
            with pytest.raises(ValueError, match="fact instant follows"):
                owner.seal_next(
                    _complete(coordinator, cycle),
                    completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
                )
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_next_cycle_accepts_only_interior_fact_before_barrier(tmp_path):
    path = tmp_path / "interior-cycle-instant.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000)
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(queue, inventory, host, BINDINGS, run_id="run")
    try:
        async with host.exclusive():
            first = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
            )
            owner.admit_old(_item(coordinator, first, "old"))
            owner.seal_old(
                _complete(coordinator, first),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            attempt = owner.dispatch_old()
            owner.settle_old(attempt, await host.wait(attempt))

            cycle = coordinator.begin_cycle(
                EvidenceInstant("2026-10-19T10:00:02.000000+00:00"), "origin"
            )
            interior = EvidenceInstant("2026-10-19T10:00:01.500000+00:00")
            fact = build_house_fact(
                fact_type="signal",
                value="interior",
                where=WHERE,
                when=interior,
                source=FactSource("sensor", "sensor.a", correlation_id="origin"),
                confidence=1,
            ).fact
            prepared = prepare_pending_fact(
                fact, coordinator.allocate_order(cycle, interior), "state"
            )
            owner.admit_next(prepared)
            owner.seal_next(
                _complete(coordinator, cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:02.000001+00:00"),
            )
            assert queue.pending_orders[-2:] == (
                prepared.candidate.order,
                AppendOrder(cycle.cycle_id, 2),
            )
    finally:
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("followup_committed", [False, True])
@pytest.mark.parametrize("last_cycle", [3, 5])
@pytest.mark.parametrize("late_during_write", [False, True])
@pytest.mark.parametrize("receipt_lost", [False, True])
async def test_multiple_completed_cycles_reconcile_one_old_inflight_write(
    tmp_path, monkeypatch, followup_committed, last_cycle, late_during_write, receipt_lost
):
    path = tmp_path / "many-cycles.sqlite3"
    _schema(path)
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    old_cycle = coordinator.begin_cycle(
        EvidenceInstant("2026-10-19T10:00:01.000000+00:00"), "origin"
    )
    old_fact = _item(coordinator, old_cycle, "old")
    marker_bytes = len(
        StreamQueueLoss("state.signal", old_fact.fact.when, old_fact.fact.when)
        .projection()
        .canonical_bytes
    )
    queue = FactRetryQueue(
        BINDINGS,
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES
        + old_fact.byte_size
        + marker_bytes
        + 2 * MARKER_BYTES,
    )
    inventory = AccountingInventory()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    owner = InFlightEvictionOwner(
        queue, inventory, host, BINDINGS, run_id="run", epoch_id="epoch-1"
    )
    original_write = QueueAttemptBatchWrite.__call__
    original_run = SQLiteTransactionWriter.run
    started, release = Event(), Event()
    followup_started, followup_release = Event(), Event()
    writes = 0
    runs = 0

    def selected_write(self, connection):
        nonlocal writes
        writes += 1
        if writes == 1:
            started.set()
            if not release.wait(5):
                raise TimeoutError("held old writer was not released")
            raise RuntimeError("old write before COMMIT")
        if writes == 2:
            followup_started.set()
            if not followup_release.wait(5):
                raise TimeoutError("held follow-up writer was not released")
            if not followup_committed:
                raise RuntimeError("follow-up before COMMIT")
        return original_write(self, connection)

    def lose_followup_receipt(self, operation):
        nonlocal runs
        runs += 1
        result = original_run(self, operation)
        if runs == 3 and followup_committed and receipt_lost:
            self.close()
            raise RuntimeError("follow-up receipt lost after COMMIT")
        return result

    try:
        async with host.exclusive():
            monkeypatch.setattr(QueueAttemptBatchWrite, "__call__", selected_write)
            monkeypatch.setattr(SQLiteTransactionWriter, "run", lose_followup_receipt)
            owner.admit_old(old_fact)
            owner.seal_old(
                _complete(coordinator, old_cycle),
                completed_at=EvidenceInstant("2026-10-19T10:00:01.000001+00:00"),
            )
            old_attempt = owner.dispatch_old()
            assert await asyncio.to_thread(started.wait, 5)
            for cycle_id in range(2, last_cycle + 1):
                cycle = coordinator.begin_cycle(
                    EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000000+00:00"), "origin"
                )
                owner.admit_next(_item(coordinator, cycle, f"v{cycle_id:02d}"))
                owner.seal_next(
                    _complete(coordinator, cycle),
                    completed_at=EvidenceInstant(f"2026-10-19T10:00:{cycle_id:02d}.000001+00:00"),
                )
            release.set()
            old_completion = await host.wait(old_attempt)
            owner.settle_old(old_attempt, old_completion)
            first = await owner.dispatch_next()
            later = coordinator.begin_cycle(
                EvidenceInstant(f"2026-10-19T10:00:{last_cycle + 1:02d}.000000+00:00"),
                "origin",
            )
            if late_during_write:
                assert await asyncio.to_thread(followup_started.wait, 5)
                owner.admit_next(_item(coordinator, later, "late"))
                owner.seal_next(
                    _complete(coordinator, later),
                    completed_at=EvidenceInstant(
                        f"2026-10-19T10:00:{last_cycle + 1:02d}.000001+00:00"
                    ),
                )
            followup_release.set()
            completion = await host.wait(first)
            assert (completion.error is None) == (followup_committed and not receipt_lost)
            first_stream_written = (
                followup_committed
                and owner._next_write is not None
                and bool(owner._next_write.attempt.stream_losses)
            )
            first_marker_items = list(owner._next_markers)
            if owner._old_batch is not None and owner._old_marker_item is not None:
                first_marker_items.insert(0, (owner._old_batch.marker, owner._old_marker_item))
            first_written_markers = (
                {
                    marker.cycle_id
                    for marker, item in first_marker_items
                    if completion.value is not None
                    and any(
                        resolution.item is item and resolution.outcome == "written"
                        for resolution in completion.value.resolutions
                    )
                }
                if completion.error is None
                else set()
            )
            owner.settle_next(first, completion)
            if not late_during_write:
                if completion.error is None:
                    assert queue.pending_orders == ()
                    with sqlite3.connect(path) as connection:
                        assert connection.execute(
                            "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                        ).fetchall() == [(cycle_id,) for cycle_id in sorted(first_written_markers)]
                    return
                owner.admit_next(_item(coordinator, later, "late"))
                owner.seal_next(
                    _complete(coordinator, later),
                    completed_at=EvidenceInstant(
                        f"2026-10-19T10:00:{last_cycle + 1:02d}.000001+00:00"
                    ),
                )
            retry = await owner.dispatch_next()
            completion = await host.wait(retry)
            assert completion.error is None
            assert completion.value is not None
            retry_marker_items = list(owner._next_markers)
            if owner._old_batch is not None and owner._old_marker_item is not None:
                retry_marker_items.insert(0, (owner._old_batch.marker, owner._old_marker_item))
            written_markers = {
                marker.cycle_id
                for marker, item in retry_marker_items
                if any(
                    resolution.item is item and resolution.outcome == "written"
                    for resolution in completion.value.resolutions
                )
            }
            owner.settle_next(retry, completion)
            if owner._next_markers:
                assert owner._next_write is None
                late_attempt = await owner.dispatch_next()
                late_completion = await host.wait(late_attempt)
                assert late_completion.error is None
                assert late_completion.value is not None
                late_marker_items = list(owner._next_markers)
                written_markers.update(
                    marker.cycle_id
                    for marker, item in late_marker_items
                    if any(
                        resolution.item is item and resolution.outcome == "written"
                        for resolution in late_completion.value.resolutions
                    )
                )
                owner.settle_next(late_attempt, late_completion)
            assert all(item.outcome == "accounted" for item in inventory.ranges())
            assert queue.pending_orders == ()
            with sqlite3.connect(path) as connection:
                assert connection.execute(
                    "SELECT cycle_id, ordinal FROM cycle_facts_v1"
                ).fetchall() == (
                    [(last_cycle, 1), (last_cycle + 1, 1)]
                    if followup_committed
                    else [(last_cycle + 1, 1)]
                )
                assert connection.execute(
                    "SELECT cycle_id FROM cycle_commit_markers_v1 ORDER BY cycle_id"
                ).fetchall() == [
                    (cycle_id,) for cycle_id in sorted(first_written_markers | written_markers)
                ]
                assert connection.execute(
                    "SELECT count(*) FROM stream_queue_losses_v1"
                ).fetchone() == (1 if first_stream_written else 0,)
                assert connection.execute(
                    "SELECT count(*) FROM global_queue_loss_epochs_v1"
                ).fetchone() == (1,)
    finally:
        release.set()
        followup_release.set()
        if host.active is not None:
            active = host.active
            result = await host.wait(active)
            host.settle(active, result, retained=True)
        await host.aclose()
