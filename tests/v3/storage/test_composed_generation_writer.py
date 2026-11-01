"""Composed generation results require matched durable writer settlement."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.composed_impact import ComposedImpactEntry
from custom_components.heima.v3.storage.composed_generation_writer import (
    ComposedGenerationWriter,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ConfirmedComposedGenerationWrite,
    prepare_composed_generation_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost
from tests.v3.support.confirmed_composed_generation import write as _write


def _host(path):
    def factory():
        writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
        writer.run(prepare_composed_generation_schema)
        return writer

    return SQLiteWriterHost(factory)


async def test_writer_delivers_confirmed_result_only_after_matched_settlement(tmp_path):
    host = _host(tmp_path / "v3.sqlite3")
    owner = ComposedGenerationWriter(host)
    write, impact = _write()
    operation = ConfirmedComposedGenerationWrite(write, impact, None)
    try:
        async with host.exclusive():
            attempt = owner.dispatch(operation)
            with pytest.raises(RuntimeError, match="already active"):
                owner.dispatch(operation)
            completion = await host.wait(attempt)
            assert host.active is attempt
            outcome, result = owner.settle(attempt, completion)
            assert outcome is not None and outcome.outcome == "committed"
            assert result is not None and result.inserted
            assert result.manifest == write.manifest
            retry = owner.dispatch(operation)
            retry_outcome, retry_result = owner.settle(retry, await host.wait(retry))
            assert retry_outcome is None
            assert retry_result is not None and not retry_result.inserted
    finally:
        await host.aclose()


async def test_failed_review_is_retained_until_explicit_abandonment(tmp_path):
    host = _host(tmp_path / "v3.sqlite3")
    owner = ComposedGenerationWriter(host)
    entry = ComposedImpactEntry("layer5", "reaction.a", "breaking", "sensor removed")
    write, impact = _write(impact_entries=(entry,))
    refused = ConfirmedComposedGenerationWrite(write, impact, None)
    accepted = ConfirmedComposedGenerationWrite(write, impact, impact.fingerprint)
    try:
        async with host.exclusive():
            attempt = owner.dispatch(refused)
            outcome, result = owner.settle(attempt, await host.wait(attempt))
            assert outcome is not None and outcome.outcome == "uncertain" and outcome.retained
            assert result is None
            with pytest.raises(RuntimeError, match="retained"):
                owner.dispatch(accepted)
            with pytest.raises(RuntimeError, match="retained"):
                owner.dispatch(accepted, retry_failed=True)
            with pytest.raises(RuntimeError, match="explicitly"):
                owner.dispatch(refused)
            assert owner.abandon_failed() == refused
            retry = owner.dispatch(accepted, retry_failed=True)
            committed, result = owner.settle(retry, await host.wait(retry))
            assert committed is not None and committed.outcome == "committed"
            assert result is not None and result.inserted
    finally:
        await host.aclose()


@given(st.integers(min_value=1, max_value=6))
@settings(max_examples=6, deadline=None)
def test_property_exact_retries_create_one_composed_manifest(count):
    async def scenario(path):
        host = _host(path)
        owner = ComposedGenerationWriter(host)
        write, impact = _write()
        operation = ConfirmedComposedGenerationWrite(write, impact, None)
        try:
            async with host.exclusive():
                for index in range(count):
                    attempt = owner.dispatch(operation)
                    outcome, result = owner.settle(attempt, await host.wait(attempt))
                    assert result is not None and result.inserted is (index == 0)
                    assert (outcome is not None) is (index == 0)
        finally:
            await host.aclose()

    with TemporaryDirectory(prefix="heima-v3-composed-writer-") as directory:
        asyncio.run(scenario(Path(directory) / "v3.sqlite3"))
