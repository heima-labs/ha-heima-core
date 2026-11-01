"""A4 immediate durable gate before confirmation occurrence or dispatch."""

import sqlite3

import pytest

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.contracts.response_ingress import VerifiedResponse
from custom_components.heima.v3.runtime.recovery_confirmation import (
    RecoveryConfirmationOwner,
    RecoveryConfirmationProposal,
)
from custom_components.heima.v3.runtime.response_ingress import ResponseIngress
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.recovery_confirmation_checkpoint_owner import (
    RecoveryConfirmationCheckpointOwner,
)
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    prepare_critical_checkpoint_entries,
    prepare_recovery_checkpoint_schema,
)
from custom_components.heima.v3.storage.sqlite_recovery_confirmation import (
    WriteRecoveryConfirmationTransition,
    read_recovery_confirmation_requests,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from custom_components.heima.v3.storage.writer_host import (
    SQLiteWriterHost,
    TransactionResult,
)

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:01.000000+00:00")


async def host_for(path):
    host = SQLiteWriterHost(lambda: SQLiteTransactionWriter(path, busy_timeout_ms=0))

    def prepare(connection):
        prepare_recovery_checkpoint_schema(connection)
        return TransactionResult(None, True)

    async with host.exclusive():
        attempt = host.dispatch("recovery_checkpoint", prepare, write_pending=True)
        completion = await host.wait(attempt)
        host.settle(attempt, completion, retained=False)
    assert completion.error is None
    return host


def proposal():
    return RecoveryConfirmationProposal(
        "episode-a",
        "blind.a",
        "position",
        Location("room", room_id="living"),
        (("position", "0.5"),),
        "proposal-a",
    )


def recovery_checkpoint(host, state):
    member = RecoveryObservationMember("sensor.power", "sensor")
    observation_set = build_recovery_observation_set("generation-a", (member,))
    checkpoint = RecoveryCheckpointOwner(host, observation_set)
    checkpoint.stage(
        prepare_critical_checkpoint_entries(
            observation_set,
            {member: {"state": state}},
        )
    )
    return checkpoint


def ingress():
    return ResponseIngress(
        lambda user_id: UserActor("resident", False) if user_id == "ha-user" else None
    )


@pytest.mark.asyncio
async def test_failure_blocks_open_and_retries_same_request(tmp_path, monkeypatch):
    host = await host_for(tmp_path / "confirmation.db")
    try:
        async with host.exclusive():
            owner = RecoveryConfirmationOwner(run_id="run-a")
            responses = ingress()
            checkpoint = RecoveryConfirmationCheckpointOwner(
                recovery_checkpoint(host, "on"), owner, responses
            )
            pending = owner.begin_outcome(
                proposal(),
                generation_fingerprint="gen-a",
                now=WHEN,
                monotonic_ns=0,
            )
            assert pending is not None
            original = WriteRecoveryConfirmationTransition.__call__
            count = 0

            def fail_once(operation, connection):
                nonlocal count
                count += 1
                if count == 1:
                    raise OSError("simulated failure")
                return original(operation, connection)

            monkeypatch.setattr(WriteRecoveryConfirmationTransition, "__call__", fail_once)
            first = checkpoint.dispatch()
            failed = await host.wait(first)
            outcome, occurrence, dispatch = checkpoint.settle(first, failed)
            assert outcome is not None and outcome.outcome == "uncertain"
            assert occurrence is None and dispatch is None and owner.open_requests() == ()
            assert (
                responses.receive(
                    request_id=pending.request.request_id,
                    action="approve",
                    ha_user_id="ha-user",
                    report_id="report-a",
                    received_at=WHEN,
                    monotonic_ns=0,
                )
                == "unknown_request"
            )
            assert owner.retry_pending() is pending
            with sqlite3.connect(tmp_path / "confirmation.db") as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_v2"
                ).fetchone() == (0,)
            retry = checkpoint.dispatch(retry_failed=True)
            committed = await host.wait(retry)
            outcome, occurrence, dispatch = checkpoint.settle(retry, committed)
            assert outcome is not None and outcome.outcome == "committed"
            assert occurrence is not None and occurrence.phase == "opened"
            assert (
                dispatch is None
                and owner.open_requests()[0].request_id == pending.request.request_id
            )
            assert isinstance(
                responses.receive(
                    request_id=pending.request.request_id,
                    action="approve",
                    ha_user_id="ha-user",
                    report_id="report-a",
                    received_at=WHEN,
                    monotonic_ns=0,
                ),
                VerifiedResponse,
            )
            with sqlite3.connect(tmp_path / "confirmation.db") as connection:
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_v2"
                ).fetchone() == (1,)
                assert connection.execute(
                    "SELECT COUNT(*) FROM recovery_checkpoint_entities_v2"
                ).fetchone() == (1,)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_approval_dispatch_only_after_matched_commit(tmp_path):
    host = await host_for(tmp_path / "confirmation.db")
    try:
        async with host.exclusive():
            owner = RecoveryConfirmationOwner(run_id="run-a")
            responses = ingress()
            checkpoint = RecoveryConfirmationCheckpointOwner(
                recovery_checkpoint(host, "on"), owner, responses
            )
            opened = owner.begin_outcome(
                proposal(),
                generation_fingerprint="gen-a",
                now=WHEN,
                monotonic_ns=0,
            )
            assert opened is not None
            attempt = checkpoint.dispatch()
            checkpoint.settle(attempt, await host.wait(attempt))
            response = responses.receive(
                request_id=opened.request.request_id,
                action="approve",
                ha_user_id="ha-user",
                report_id="report-a",
                received_at=LATER,
                monotonic_ns=1_000_000_000,
            )
            assert isinstance(response, VerifiedResponse)
            approved = owner.begin_response(
                response,
                proposal(),
                generation_fingerprint="gen-a",
                now=LATER,
                monotonic_ns=1_000_000_000,
                resident_recipient_exists=True,
            )
            assert approved is not None and approved != "awaiting_resident_answer"
            attempt = checkpoint.dispatch()
            assert owner.open_requests() and owner.retry_pending() is approved
            completion = await host.wait(attempt)
            _, occurrence, dispatch = checkpoint.settle(attempt, completion)
            assert occurrence is not None and occurrence.terminal_state == "approved"
            assert dispatch is not None and dispatch.request_id == response.request_id
            assert owner.open_requests() == ()
            assert (
                responses.receive(
                    request_id=response.request_id,
                    action="approve",
                    ha_user_id="ha-user",
                    report_id="report-b",
                    received_at=LATER,
                    monotonic_ns=1_000_000_000,
                )
                == "unknown_request"
            )
            read_attempt = host.dispatch(
                "recovery_checkpoint",
                lambda connection: TransactionResult(
                    read_recovery_confirmation_requests(connection), False
                ),
                write_pending=False,
            )
            read_completion = await host.wait(read_attempt)
            host.settle(read_attempt, read_completion, retained=False)
            assert read_completion.value is not None
            assert read_completion.value[0].actor_ref == "ha-user"
    finally:
        await host.aclose()
