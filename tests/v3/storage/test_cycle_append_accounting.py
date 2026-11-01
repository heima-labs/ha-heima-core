"""Full completed-cycle append membership before any closure candidate."""

from contextlib import closing
from functools import partial
from sqlite3 import connect

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    CompletedCycleBoundary,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration
from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from custom_components.heima.v3.storage.cycle_append_accounting import (
    CycleAppendAccounting,
    FullCycleAppendSnapshot,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

WHEN = "2026-10-16T10:00:00.000000+00:00"


def cycle():
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=5)
    context = coordinator.begin_cycle(WHEN, "test")
    return coordinator, context


def host(path):
    with closing(connect(path, autocommit=True)) as connection:
        connection.execute("CREATE TABLE obligations (sequence INTEGER PRIMARY KEY, outcome TEXT)")
    return SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))


def write(resolutions):
    def operation(connection):
        for resolution in resolutions:
            connection.execute(
                "INSERT INTO obligations VALUES (?, ?)",
                (resolution.item.sequence, resolution.outcome),
            ).close()
        return TransactionResult(AccountedSQLResult(resolutions), True)

    return operation


async def test_later_dag_append_and_independent_obligations_need_matched_receipts(tmp_path):
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    first = appends.register_append(coordinator.allocate_order(context), "fact")
    intake = coordinator.capture_input_barrier(context)
    audit = inventory.register("audit")
    second = appends.register_append(coordinator.allocate_order(context), "fact")
    loss = inventory.register("loss")
    completed = coordinator.complete_cycle(context)
    snapshot = appends.seal(completed)
    assert type(snapshot) is FullCycleAppendSnapshot
    assert intake.max_append_ordinal == 1
    assert snapshot.completed.max_append_ordinal == 2
    assert snapshot.accounting.through_sequence == 4
    assert not snapshot.is_accounted(
        previously_accounted_through=0, inventory_complete=True, producer_blocked_at=None
    )

    writer = host(tmp_path / "accounting.db")
    try:
        async with writer.exclusive():
            first_resolution = (AccountingResolution(first, "written"),)
            attempt = inventory.dispatch(writer, "facts", first_resolution, write(first_resolution))
            completion = await writer.wait(attempt)
            inventory.settle(writer, attempt, completion, retained=True)
            assert not snapshot.is_accounted(
                previously_accounted_through=0, inventory_complete=True, producer_blocked_at=None
            )
            rest = (
                AccountingResolution(audit, "written"),
                AccountingResolution(second, "loss_declared"),
                AccountingResolution(loss, "written"),
            )
            attempt = inventory.dispatch(writer, "metadata", rest, write(rest))
            completion = await writer.wait(attempt)
            inventory.settle(writer, attempt, completion, retained=True)
            assert snapshot.is_accounted(
                previously_accounted_through=0, inventory_complete=True, producer_blocked_at=None
            )
            assert not snapshot.is_accounted(
                previously_accounted_through=0, inventory_complete=False, producer_blocked_at=None
            )
            assert not snapshot.is_accounted(
                previously_accounted_through=0, inventory_complete=True, producer_blocked_at=WHEN
            )
    finally:
        await writer.aclose()


@pytest.mark.parametrize("omission", ["before_intake", "after_intake"])
def test_seal_rejects_missing_accepted_append_on_either_side_of_intake(omission):
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    first = coordinator.allocate_order(context)
    if omission == "after_intake":
        appends.register_append(first, "fact")
    coordinator.capture_input_barrier(context)
    coordinator.allocate_order(context)
    completed = coordinator.complete_cycle(context)
    with pytest.raises(ValueError, match="unregistered"):
        appends.seal(completed)
    assert inventory.through_sequence == (1 if omission == "after_intake" else 0)


@pytest.mark.parametrize(
    "order,kind,error",
    [
        (AppendOrder(7, 1), "fact", ValueError),
        (AppendOrder(6, 2), "fact", ValueError),
        (AppendOrder(6, 1), "loss", ValueError),
        (AppendOrder(6, 1), "continuity", ValueError),
        (AppendOrder(6, 1), 1, ValueError),
    ],
)
def test_invalid_registration_does_not_allocate_accounting_obligation(order, kind, error):
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, 6)
    with pytest.raises(error):
        appends.register_append(order, kind)
    assert inventory.through_sequence == 0


def test_duplicate_and_post_seal_registration_are_rejected():
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    order = coordinator.allocate_order(context)
    appends.register_append(order, "audit")
    with pytest.raises(ValueError, match="already"):
        appends.register_append(order, "fact")
    coordinator.capture_input_barrier(context)
    appends.seal(coordinator.complete_cycle(context))
    with pytest.raises(RuntimeError, match="sealed"):
        appends.register_append(AppendOrder(6, 2), "fact")
    with pytest.raises(RuntimeError, match="sealed"):
        appends.seal(None)
    assert inventory.through_sequence == 1


def test_empty_completed_cycle_seals_without_inventing_a_fact():
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    coordinator.capture_input_barrier(context)
    snapshot = appends.seal(coordinator.complete_cycle(context))
    assert snapshot.completed.max_append_ordinal == 0
    assert snapshot.accounting.through_sequence == 0
    assert snapshot.is_accounted(
        previously_accounted_through=0, inventory_complete=True, producer_blocked_at=None
    )


def test_many_append_positions_use_constant_size_membership_metadata():
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, 6)
    for ordinal in range(1, 10_001):
        item = appends.register_append(AppendOrder(6, ordinal), "fact")
        inventory.forget_discarded(item)
    assert inventory.through_sequence == 10_000
    assert len(inventory._items) == 0
    assert not any(isinstance(value, (set, dict, list)) for value in vars(appends).values())


def test_snapshot_cannot_be_constructed_without_sealing():
    with pytest.raises(TypeError):
        FullCycleAppendSnapshot()


def test_seal_rejects_foreign_cycle_and_inconsistent_completed_boundary():
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    appends.register_append(coordinator.allocate_order(context), "fact")
    intake = coordinator.capture_input_barrier(context)
    completed = coordinator.complete_cycle(context)
    foreign = object.__new__(CompletedCycleBoundary)
    object.__setattr__(foreign, "input_barrier", type(intake)(7, WHEN, 1))
    object.__setattr__(foreign, "max_append_ordinal", 1)
    with pytest.raises(ValueError, match="another"):
        appends.seal(foreign)
    malformed = object.__new__(CompletedCycleBoundary)
    object.__setattr__(malformed, "input_barrier", intake)
    object.__setattr__(malformed, "max_append_ordinal", 0)
    with pytest.raises(ValueError, match="precedes intake"):
        appends.seal(malformed)
    assert appends.seal(completed).completed is completed


@settings(max_examples=30, deadline=None)
@given(st.integers(min_value=0, max_value=30), st.integers(min_value=0, max_value=30))
def test_property_seal_requires_every_final_append_even_after_intake(before, after):
    coordinator, context = cycle()
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, context.cycle_id)
    for _ in range(before):
        appends.register_append(coordinator.allocate_order(context), "fact")
    coordinator.capture_input_barrier(context)
    for _ in range(after):
        appends.register_append(coordinator.allocate_order(context), "fact")
    completed = coordinator.complete_cycle(context)
    assert appends.seal(completed).completed.max_append_ordinal == before + after
    assert inventory.through_sequence == before + after
