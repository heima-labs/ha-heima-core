"""Committed consent authority is published and restored as a session projection."""

import asyncio
from sqlite3 import connect
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.reaction_authority import (
    ConsentAuthorityRequest,
    ReactionAuthorityRequest,
)
from custom_components.heima.v3.storage.writer_host import TransactionResult


@pytest.mark.asyncio
async def test_consent_authority_projection_survives_restart(tmp_path):
    path = tmp_path / "governance.sqlite3"
    runtime = await start_ha_runtime(path)
    person = SimpleNamespace(
        ha_person_id="person-1", household_role="resident", ha_user_id="resident-1"
    )
    runtime._publish_active(
        SimpleNamespace(
            registry=SimpleNamespace(persons=SimpleNamespace(persons=(person,))),
            current_invalidated=frozenset(),
        )
    )
    try:
        assert await runtime.consent_authority_person_ids() == ()
        request = ConsentAuthorityRequest("op-1", "corr-1", "admin-1", None, ("person-1",), ())
        result = await runtime.command_consent_authority(request, is_admin=True)
        assert result.outcome == "applied"
        assert await runtime.consent_authority_person_ids() == ("person-1",)
    finally:
        await runtime.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert await restarted.consent_authority_person_ids() == ("person-1",)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
async def test_promotion_waits_for_an_active_cycle_write_before_using_the_writer(tmp_path):
    path = tmp_path / "governance-busy.sqlite3"
    runtime = await start_ha_runtime(path)
    with connect(path) as connection:
        connection.execute(
            "INSERT INTO reaction_roots_v1 VALUES (?, ?, ?, ?)",
            ("routine", "generation-1", "admin-1", "2026-10-31T10:00:00+00:00"),
        )
        connection.execute(
            "INSERT INTO reaction_configurations_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "generation-1",
                "routine",
                0,
                "routine.actuation_bundle",
                "1",
                "fingerprint",
                "plan",
                "admin-1",
                "2026-10-31T10:00:00+00:00",
            ),
        )
    runtime._publish_active(
        SimpleNamespace(
            registry=SimpleNamespace(persons=SimpleNamespace(persons=())),
            current_invalidated=frozenset(),
        )
    )
    host = runtime.writer_host
    request = ReactionAuthorityRequest(
        "promote",
        "promote-busy",
        "correlation-1",
        "admin-1",
        "routine",
        "generation-1",
        None,
    )
    try:
        async with host.exclusive():
            blocker = host.dispatch(
                "reaction_governance", lambda _: TransactionResult(None, False), write_pending=False
            )
            promotion = asyncio.create_task(
                runtime.command_reaction_authority(request, is_admin=True)
            )
            await asyncio.sleep(0)
            completion = await host.wait(blocker)
            host.settle(blocker, completion, retained=False)
        result = await promotion
        assert result.outcome == "applied"
    finally:
        await runtime.aclose()
