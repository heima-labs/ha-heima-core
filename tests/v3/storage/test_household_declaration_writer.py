"""Household command results appear only after a matched durable completion."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.guest_stay import HouseholdDeclaration
from custom_components.heima.v3.storage.household_declaration_writer import (
    HouseholdDeclarationWriter,
)
from custom_components.heima.v3.storage.sqlite_household_declarations import (
    WriteHouseholdDeclaration,
    prepare_household_declaration_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost


def _operation(operation_id="op1", declaration_id="d1"):
    declaration = HouseholdDeclaration(
        declaration_id,
        "household.guest_stay",
        EvidenceInstant("2026-10-24T10:00:00.000000+00:00"),
        None,
        (),
        "user.alex",
        1,
    )
    return WriteHouseholdDeclaration(operation_id, declaration)


def _host(path):
    def factory():
        writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
        writer.run(prepare_household_declaration_schema)
        return writer

    return SQLiteWriterHost(factory)


async def test_writer_settles_durable_create_and_exact_retry_before_returning_result(tmp_path):
    host = _host(tmp_path / "declarations.sqlite3")
    owner = HouseholdDeclarationWriter(host)
    operation = _operation()
    try:
        async with host.exclusive():
            attempt = owner.dispatch(operation)
            with pytest.raises(RuntimeError, match="already active"):
                owner.dispatch(operation)
            completion = await host.wait(attempt)
            assert host.active is attempt
            outcome, result = owner.settle(attempt, completion)
            assert outcome is not None and outcome.outcome == "committed"
            assert result is not None and result.inserted is True
            assert result.declaration == operation.declaration
            replay = owner.dispatch(operation)
            replay_completion = await host.wait(replay)
            replay_outcome, replay_result = owner.settle(replay, replay_completion)
            assert replay_outcome is None
            assert replay_result is not None and replay_result.inserted is False
    finally:
        await host.aclose()


async def test_failed_command_retains_exact_attempt_until_explicit_disposition(tmp_path):
    host = _host(tmp_path / "declarations.sqlite3")
    owner = HouseholdDeclarationWriter(host)
    first = _operation()
    try:
        async with host.exclusive():
            attempt = owner.dispatch(first)
            owner.settle(attempt, await host.wait(attempt))
            conflict = _operation("op2", "d1")
            attempt = owner.dispatch(conflict)
            completion = await host.wait(attempt)
            outcome, result = owner.settle(attempt, completion)
            assert (
                outcome is not None
                and outcome.outcome == "uncertain"
                and outcome.retained is True
                and result is None
            )
            with pytest.raises(RuntimeError, match="retained"):
                owner.dispatch(_operation("op3", "d3"))
            with pytest.raises(RuntimeError, match="explicitly"):
                owner.dispatch(conflict)
            assert owner.abandon_failed() == conflict
            with pytest.raises(RuntimeError, match="No settled"):
                owner.abandon_failed()
            next_attempt = owner.dispatch(_operation("op3", "d3"), retry_failed=True)
            next_outcome, next_result = owner.settle(next_attempt, await host.wait(next_attempt))
            assert next_outcome is not None and next_outcome.outcome == "committed"
            assert next_result is not None and next_result.declaration.declaration_id == "d3"
    finally:
        await host.aclose()


@given(st.integers(min_value=1, max_value=10))
@settings(max_examples=10, deadline=None)
def test_exact_retry_count_never_creates_a_second_durable_revision(count):
    async def scenario(path):
        host = _host(path)
        owner = HouseholdDeclarationWriter(host)
        operation = _operation()
        try:
            async with host.exclusive():
                for index in range(count):
                    attempt = owner.dispatch(operation)
                    outcome, result = owner.settle(attempt, await host.wait(attempt))
                    assert result is not None and result.inserted is (index == 0)
                    assert (outcome is not None) is (index == 0)
        finally:
            await host.aclose()

    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory) / "retries.sqlite3"))
