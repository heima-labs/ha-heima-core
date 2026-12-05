"""Matched accounting membership, independent obligations and prefix proof."""

from contextlib import closing
from functools import partial
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingItem,
    AccountingResolution,
    OrderlyDrainProof,
)
from custom_components.heima.v3.storage.continuity_accounting import (
    DurabilityRange,
    continuity_barrier_accounted,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from custom_components.heima.v3.storage.writer_host import (
    SQLiteWriterHost,
    TransactionResult,
)

NOW = "2026-10-16T10:00:00.000000+00:00"


def host(path):
    with closing(connect(path, autocommit=True)) as connection:
        connection.execute("CREATE TABLE obligations (sequence INTEGER PRIMARY KEY, outcome TEXT)")
    return SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))


def rows(path):
    with closing(connect(path, autocommit=True)) as connection:
        return tuple(
            connection.execute("SELECT sequence, outcome FROM obligations ORDER BY sequence")
        )


def write(resolutions, *, reported=None, fail=False):
    def operation(connection):
        for resolution in resolutions:
            connection.execute(
                "INSERT INTO obligations VALUES (?, ?) ON CONFLICT(sequence) DO NOTHING",
                (resolution.item.sequence, resolution.outcome),
            ).close()
        if fail:
            raise RuntimeError("forced precommit failure")
        return TransactionResult(
            AccountedSQLResult(resolutions if reported is None else reported), True
        )

    return operation


async def settle(inventory, writer, attempt, *, retained=True):
    completion = await writer.wait(attempt)
    outcome = inventory.settle(writer, attempt, completion, retained=retained)
    return completion, outcome


def accounted(inventory, *, previous=0, inventory_complete=True):
    return continuity_barrier_accounted(
        inventory.barrier(NOW),
        inventory.ranges(),
        previously_accounted_through=previous,
        inventory_complete=inventory_complete,
        producer_blocked_at=None,
    )


async def test_fact_audit_and_loss_require_independent_matched_receipts(tmp_path):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    audit = inventory.register("audit")
    loss = inventory.register("loss")
    try:
        async with writer.exclusive():
            assert not accounted(inventory)
            first = (AccountingResolution(fact, "written"),)
            attempt = inventory.dispatch(writer, "facts", first, write(first))
            assert not accounted(inventory)  # SQLite has not issued a matched receipt.
            completion, outcome = await settle(inventory, writer, attempt)
            assert completion.error is None and outcome.outcome == "committed"
            assert [(r.first_sequence, r.last_sequence, r.outcome) for r in inventory.ranges()] == [
                (1, 1, "accounted"),
                (2, 3, "pending"),
            ]
            assert not accounted(inventory)
            remaining = (
                AccountingResolution(audit, "written"),
                AccountingResolution(loss, "written"),
            )
            attempt = inventory.dispatch(writer, "metadata", remaining, write(remaining))
            await settle(inventory, writer, attempt)
            assert accounted(inventory)
            assert not accounted(inventory, inventory_complete=False)
            assert rows(path) == ((1, "written"), (2, "written"), (3, "written"))
    finally:
        await writer.aclose()


async def test_loss_declaration_resolves_discarded_fact_only_after_commit(tmp_path):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    declaration = inventory.register("loss")
    resolutions = (
        AccountingResolution(fact, "loss_declared"),
        AccountingResolution(declaration, "written"),
    )
    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(writer, "loss", resolutions, write(resolutions))
            await settle(inventory, writer, attempt)
            assert accounted(inventory)
            assert rows(path) == ((1, "loss_declared"), (2, "written"))
    finally:
        await writer.aclose()


async def test_many_discarded_obligations_remain_pending_without_one_object_each(tmp_path):
    path = tmp_path / "compacted-loss.db"
    writer = host(path)
    inventory = AccountingInventory()
    for _ in range(10_000):
        inventory.forget_discarded(inventory.register("fact"))
    assert inventory._items == {}
    assert [
        (entry.first_sequence, entry.last_sequence, entry.outcome) for entry in inventory.ranges()
    ] == [(1, 10_000, "pending")]
    loss = inventory.register("loss")
    resolutions = (AccountingResolution(loss, "written"),)

    def loss_write(connection):
        connection.execute("INSERT INTO obligations VALUES (10001, 'written')")
        return TransactionResult(AccountedSQLResult(resolutions, forgotten_through=10_000), True)

    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(
                writer, "loss", resolutions, loss_write, forgotten_through=10_000
            )
            assert not accounted(inventory)
            await settle(inventory, writer, attempt)
            assert inventory._items == {}
            assert inventory.ranges() == (DurabilityRange(1, 10_001, "accounted"),)
            assert accounted(inventory)
            inventory.freeze_orderly_drain(NOW)
            with pytest.raises(RuntimeError, match="loss"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    finally:
        await writer.aclose()


@seed(3145)
@settings(max_examples=30)
@given(st.lists(st.booleans(), min_size=1, max_size=25).filter(any))
async def test_generated_forgotten_loss_proof_preserves_interleaved_retained_items(discarded):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "interleaved-loss.db"
        writer = host(path)
        inventory = AccountingInventory()
        retained = []
        for should_discard in discarded:
            item = inventory.register("fact")
            if should_discard:
                inventory.forget_discarded(item)
            else:
                retained.append(item)
        loss = inventory.register("loss")
        resolution = (AccountingResolution(loss, "written"),)

        def loss_write(connection):
            connection.execute("INSERT INTO obligations VALUES (?, 'written')", (loss.sequence,))
            return TransactionResult(
                AccountedSQLResult(resolution, forgotten_through=len(discarded)), True
            )

        try:
            async with writer.exclusive():
                attempt = inventory.dispatch(
                    writer, "loss", resolution, loss_write, forgotten_through=len(discarded)
                )
                await settle(inventory, writer, attempt)
                assert accounted(inventory) is (not retained)
                assert set(inventory._items) == {item.sequence for item in retained}
                if retained:
                    remaining = tuple(AccountingResolution(item, "written") for item in retained)
                    attempt = inventory.dispatch(writer, "facts", remaining, write(remaining))
                    await settle(inventory, writer, attempt)
                assert accounted(inventory)
                assert inventory.ranges() == (DurabilityRange(1, len(discarded) + 1, "accounted"),)
        finally:
            await writer.aclose()


@seed(3145)
@settings(max_examples=40)
@given(
    retained=st.lists(st.booleans(), min_size=1, max_size=30),
    first=st.integers(min_value=0, max_value=30),
    second=st.integers(min_value=0, max_value=30),
)
def test_pending_owner_suffix_excludes_forgotten_items(retained, first, second):
    inventory = AccountingInventory()
    items = []
    for keep in retained:
        item = inventory.register("fact")
        if keep:
            items.append(item)
        else:
            inventory.forget_discarded(item)
    earlier, later = sorted((first, second))
    earlier_pending = inventory.pending_items_since(earlier)
    later_pending = inventory.pending_items_since(later)
    assert later_pending <= earlier_pending
    assert earlier_pending - later_pending == {
        item for item in items if earlier < item.sequence <= later
    }


async def test_forgotten_boundary_requires_exact_sql_membership_and_matched_commit(tmp_path):
    path = tmp_path / "forgotten-membership.db"
    writer = host(path)
    inventory = AccountingInventory()
    discarded = inventory.register("audit")
    inventory.forget_discarded(discarded)
    loss = inventory.register("loss")
    resolution = (AccountingResolution(loss, "written"),)

    def incorrect(connection):
        connection.execute("INSERT INTO obligations VALUES (2, 'written')")
        return TransactionResult(AccountedSQLResult(resolution), True)

    try:
        async with writer.exclusive():
            with pytest.raises(ValueError, match="current original"):
                inventory.forget_discarded(discarded)
            with pytest.raises(ValueError, match="Only discarded"):
                inventory.forget_discarded(loss)
            attempt = inventory.dispatch(writer, "loss", resolution, incorrect, forgotten_through=1)
            completion, _ = await settle(inventory, writer, attempt)
            assert isinstance(completion.error, ValueError)
            assert not accounted(inventory)
            assert rows(path) == ()

            def correct(connection):
                connection.execute("INSERT INTO obligations VALUES (2, 'written')")
                return TransactionResult(AccountedSQLResult(resolution, forgotten_through=1), True)

            retry = inventory.dispatch(
                writer, "loss", resolution, correct, forgotten_through=1, retry_failed=True
            )
            await settle(inventory, writer, retry)
            assert accounted(inventory)
    finally:
        await writer.aclose()


async def test_active_writer_item_cannot_be_forgotten_before_durability_probe(tmp_path):
    path = tmp_path / "active-forget.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    resolution = (AccountingResolution(fact, "written"),)
    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(writer, "facts", resolution, write(resolution))
            with pytest.raises(RuntimeError, match="active writer"):
                inventory.forget_discarded(fact)
            assert inventory._items[fact.sequence] is fact
            await settle(inventory, writer, attempt)
            assert accounted(inventory)
    finally:
        await writer.aclose()


async def test_orderly_drain_distinguishes_written_from_retired_loss(tmp_path):
    path = tmp_path / "orderly-loss.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    audit = inventory.register("audit")
    try:
        async with writer.exclusive():
            barrier = inventory.freeze_orderly_drain(NOW)
            assert barrier.through_sequence == 2
            with pytest.raises(RuntimeError, match="frozen"):
                inventory.register("fact")
            with pytest.raises(RuntimeError, match="pending"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
            resolutions = (
                AccountingResolution(fact, "loss_declared"),
                AccountingResolution(audit, "written"),
            )
            attempt = inventory.dispatch(writer, "loss", resolutions, write(resolutions))
            await settle(inventory, writer, attempt)
            inventory.retire_accounted_through(2)
            assert inventory.ranges() == () and accounted(inventory, previous=2)
            with pytest.raises(RuntimeError, match="loss"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    finally:
        await writer.aclose()


async def test_orderly_drain_issues_proof_only_after_matched_written_settlement(
    tmp_path,
):
    path = tmp_path / "orderly-written.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    audit = inventory.register("audit")
    try:
        async with writer.exclusive():
            inventory.freeze_orderly_drain(NOW)
            resolutions = (
                AccountingResolution(fact, "written"),
                AccountingResolution(audit, "written"),
            )
            attempt = inventory.dispatch(writer, "facts", resolutions, write(resolutions))
            with pytest.raises(RuntimeError, match="pending"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
            await settle(inventory, writer, attempt)
            inventory.retire_accounted_through(2)
            with pytest.raises(RuntimeError, match="complete"):
                inventory.require_written_drain(inventory_complete=False, producer_blocked_at=None)
            with pytest.raises(RuntimeError, match="blocked"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=NOW)
            proof = inventory.require_written_drain(
                inventory_complete=True, producer_blocked_at=None
            )
            assert type(proof) is OrderlyDrainProof
            assert proof.barrier.through_sequence == 2 and proof.barrier.observed_at == NOW
            assert rows(path) == ((1, "written"), (2, "written"))
    finally:
        await writer.aclose()


async def test_orderly_drain_failed_loss_write_can_retry_as_written(tmp_path):
    path = tmp_path / "orderly-retry.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    inventory.freeze_orderly_drain(NOW)
    try:
        async with writer.exclusive():
            loss = (AccountingResolution(fact, "loss_declared"),)
            attempt = inventory.dispatch(writer, "loss", loss, write(loss, fail=True))
            completion, _ = await settle(inventory, writer, attempt)
            assert isinstance(completion.error, RuntimeError)
            with pytest.raises(RuntimeError, match="pending"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
            written = (AccountingResolution(fact, "written"),)
            retry = inventory.dispatch(writer, "facts", written, write(written), retry_failed=True)
            await settle(inventory, writer, retry)
            assert (
                inventory.require_written_drain(
                    inventory_complete=True, producer_blocked_at=None
                ).barrier.through_sequence
                == 1
            )
            assert rows(path) == ((1, "written"),)
    finally:
        await writer.aclose()


def test_orderly_empty_boundary_and_invalid_inputs():
    inventory = AccountingInventory()
    with pytest.raises(RuntimeError, match="not been frozen"):
        inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    with pytest.raises(ValueError):
        inventory.freeze_orderly_drain("invalid")
    barrier = inventory.freeze_orderly_drain(NOW)
    assert barrier.through_sequence == 0
    with pytest.raises(RuntimeError, match="already frozen"):
        inventory.freeze_orderly_drain(NOW)
    assert (
        inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None).barrier
        is barrier
    )


async def test_failed_sql_and_membership_mismatch_leave_inventory_pending(tmp_path):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    audit = inventory.register("audit")
    resolutions = (
        AccountingResolution(fact, "written"),
        AccountingResolution(audit, "written"),
    )
    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(
                writer, "facts", resolutions, write(resolutions, reported=resolutions[:1])
            )
            completion, outcome = await settle(inventory, writer, attempt)
            assert isinstance(completion.error, ValueError) and outcome.outcome == "uncertain"
            assert rows(path) == () and not accounted(inventory)
            # Ordinary dispatch must not reconnect a failed writer by default.
            attempt = inventory.dispatch(writer, "facts", resolutions, write(resolutions))
            completion, outcome = await settle(inventory, writer, attempt)
            assert completion.error is not None and outcome is None
            assert rows(path) == () and not accounted(inventory)
            attempt = inventory.dispatch(
                writer,
                "facts",
                resolutions,
                write(resolutions, fail=True),
                retry_failed=True,
            )
            completion, outcome = await settle(inventory, writer, attempt)
            assert isinstance(completion.error, RuntimeError) and outcome.outcome == "uncertain"
            assert rows(path) == () and not accounted(inventory)
            attempt = inventory.dispatch(
                writer, "facts", resolutions, write(resolutions), retry_failed=True
            )
            await settle(inventory, writer, attempt)
            assert accounted(inventory)
    finally:
        await writer.aclose()


@pytest.mark.parametrize("mismatch", ["outcome", "identity", "order"])
async def test_sql_membership_must_match_original_items_and_dispositions(tmp_path, mismatch):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    first = inventory.register("fact")
    second = inventory.register("audit")
    expected = (
        AccountingResolution(first, "written"),
        AccountingResolution(second, "written"),
    )
    if mismatch == "outcome":
        reported = (AccountingResolution(first, "loss_declared"), expected[1])
    elif mismatch == "identity":
        clone = object.__new__(AccountingItem)
        object.__setattr__(clone, "sequence", first.sequence)
        object.__setattr__(clone, "kind", first.kind)
        reported = (AccountingResolution(clone, "written"), expected[1])
    else:
        reported = tuple(reversed(expected))
    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(
                writer, "facts", expected, write(expected, reported=reported)
            )
            completion, _ = await settle(inventory, writer, attempt)
            assert isinstance(completion.error, ValueError)
            assert rows(path) == () and not accounted(inventory)
    finally:
        await writer.aclose()


async def test_exact_noop_replay_can_resolve_pending_after_uncertain_commit(tmp_path):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    resolution = (AccountingResolution(fact, "written"),)
    try:
        async with writer.exclusive():
            # Simulate a prior COMMIT with lost coordinator acknowledgement.
            with closing(connect(path, autocommit=True)) as connection:
                connection.execute("INSERT INTO obligations VALUES (1, 'written')")

            def replay(connection):
                assert connection.execute(
                    "SELECT outcome FROM obligations WHERE sequence=1"
                ).fetchone() == ("written",)
                return TransactionResult(AccountedSQLResult(resolution), False)

            attempt = inventory.dispatch(writer, "facts", resolution, replay)
            completion, outcome = await settle(inventory, writer, attempt)
            assert completion.error is None and outcome is None
            assert accounted(inventory) and rows(path) == ((1, "written"),)
    finally:
        await writer.aclose()


async def test_foreign_and_duplicate_receipt_rejected_without_releasing_current_attempt(
    tmp_path,
):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    fact = inventory.register("fact")
    resolution = (AccountingResolution(fact, "written"),)
    try:
        async with writer.exclusive():
            attempt = inventory.dispatch(writer, "facts", resolution, write(resolution))
            completion = await writer.wait(attempt)
            other = AccountingInventory()
            with pytest.raises(RuntimeError, match="not current"):
                other.settle(writer, attempt, completion, retained=True)
            assert not accounted(inventory)
            inventory.settle(writer, attempt, completion, retained=True)
            with pytest.raises(RuntimeError, match="not current"):
                inventory.settle(writer, attempt, completion, retained=True)
            assert accounted(inventory)
    finally:
        await writer.aclose()


async def test_resolved_prefix_retires_after_trusted_watermark_and_sequence_never_reuses(
    tmp_path,
):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    first = inventory.register("fact")
    second = inventory.register("audit")
    try:
        async with writer.exclusive():
            with pytest.raises(RuntimeError, match="unresolved"):
                inventory.retire_accounted_through(1)
            resolution = (AccountingResolution(first, "written"),)
            attempt = inventory.dispatch(writer, "facts", resolution, write(resolution))
            await settle(inventory, writer, attempt)
            with pytest.raises(RuntimeError, match="unresolved"):
                inventory.retire_accounted_through(2)
            assert inventory.retired_through == 0  # Rejection is atomic.
            inventory.retire_accounted_through(1)
            inventory.retire_accounted_through(
                1
            )  # Repeated durable-prefix notification is harmless.
            assert inventory.retired_through == 1 and inventory.ranges()[0].first_sequence == 2
            assert not accounted(inventory, previous=1)
            third = inventory.register("continuity")
            assert third.sequence == 3 and second.sequence == 2
            with pytest.raises(ValueError, match="current pending"):
                inventory._require_resolutions((AccountingResolution(first, "written"),))
            with pytest.raises(ValueError, match="advance"):
                inventory.retire_accounted_through(0)
            with pytest.raises(ValueError, match="advance"):
                inventory.retire_accounted_through(4)
    finally:
        await writer.aclose()


async def test_sparse_middle_receipt_preserves_both_pending_neighbors(tmp_path):
    path = tmp_path / "inventory.db"
    writer = host(path)
    inventory = AccountingInventory()
    first = inventory.register("fact")
    middle = inventory.register("audit")
    last = inventory.register("continuity")
    try:
        async with writer.exclusive():
            resolution = (AccountingResolution(middle, "written"),)
            attempt = inventory.dispatch(writer, "audit", resolution, write(resolution))
            await settle(inventory, writer, attempt)
            assert [(r.first_sequence, r.last_sequence, r.outcome) for r in inventory.ranges()] == [
                (1, 1, "pending"),
                (2, 2, "accounted"),
                (3, 3, "pending"),
            ]
            assert not accounted(inventory)
            assert first.sequence == 1 and last.sequence == 3
    finally:
        await writer.aclose()


def test_registration_and_membership_boundaries():
    inventory = AccountingInventory()
    assert inventory.through_sequence == 0 and accounted(inventory)
    with pytest.raises(TypeError):
        AccountingItem()
    with pytest.raises((TypeError, ValueError)):
        inventory.register("other")
    first = inventory.register("fact")
    assert first.sequence == 1 and not accounted(inventory)
    with pytest.raises(ValueError, match="twice"):
        inventory._require_resolutions(
            (
                AccountingResolution(first, "written"),
                AccountingResolution(first, "written"),
            )
        )
    with pytest.raises(ValueError, match="current pending"):
        inventory._require_resolutions(
            (AccountingResolution(AccountingInventory().register("fact"), "written"),)
        )
    boundary = inventory.register("continuity")
    inventory._require_resolutions((AccountingResolution(boundary, "loss_declared"),))
    with pytest.raises(ValueError, match="cannot be resolved"):
        inventory._require_resolutions(
            (AccountingResolution(inventory.register("loss"), "loss_declared"),)
        )
    with pytest.raises(ValueError, match="at least one"):
        inventory._require_resolutions(())


async def test_evicted_continuity_boundary_settles_only_with_durable_loss_receipt(tmp_path):
    path = tmp_path / "evicted-boundary.db"
    writer = host(path)
    inventory = AccountingInventory()
    boundary = inventory.register("continuity")
    declaration = inventory.register("loss")
    try:
        async with writer.exclusive():
            assert not accounted(inventory)
            resolutions = (
                AccountingResolution(boundary, "loss_declared"),
                AccountingResolution(declaration, "written"),
            )
            attempt = inventory.dispatch(writer, "loss", resolutions, write(resolutions))
            completion, _outcome = await settle(inventory, writer, attempt)
            assert completion.error is None
            assert rows(path) == ((1, "loss_declared"), (2, "written"))
            assert accounted(inventory)
            inventory.freeze_orderly_drain(NOW)
            with pytest.raises(RuntimeError, match="declared loss"):
                inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    finally:
        await writer.aclose()


@seed(3145)
@settings(max_examples=40, deadline=None)
@given(
    records=st.lists(
        st.tuples(
            st.sampled_from(["fact", "audit"]),
            st.sampled_from(["written", "loss_declared"]),
        ),
        max_size=12,
    )
)
async def test_generated_mixed_membership_resolves_exactly_once_on_disk(records):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "inventory.db"
        writer = host(path)
        inventory = AccountingInventory()
        resolutions = tuple(
            AccountingResolution(inventory.register(kind), outcome) for kind, outcome in records
        )
        try:
            async with writer.exclusive():
                assert inventory.through_sequence == len(records)
                assert accounted(inventory) is (not records)
                if resolutions:
                    attempt = inventory.dispatch(writer, "facts", resolutions, write(resolutions))
                    await settle(inventory, writer, attempt)
                assert accounted(inventory)
                inventory.freeze_orderly_drain(NOW)
                inventory.retire_accounted_through(len(records))
                if all(outcome == "written" for _, outcome in records):
                    assert inventory.require_written_drain(
                        inventory_complete=True, producer_blocked_at=None
                    ).barrier.through_sequence == len(records)
                else:
                    with pytest.raises(RuntimeError, match="loss"):
                        inventory.require_written_drain(
                            inventory_complete=True, producer_blocked_at=None
                        )
                assert inventory._items == {}  # Resolved work cannot accumulate as a second queue.
                assert len(inventory.ranges()) <= 1
                assert rows(path) == tuple(
                    (sequence, outcome) for sequence, (_, outcome) in enumerate(records, 1)
                )
        finally:
            await writer.aclose()
