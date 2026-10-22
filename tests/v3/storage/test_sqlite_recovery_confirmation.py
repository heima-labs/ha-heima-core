"""A4 durable confirmation transitions and prior-run audit recovery."""

import sqlite3
from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.recovery_confirmation import (
    RecoveryConfirmationOwner,
    RecoveryConfirmationProposal,
)
from custom_components.heima.v3.storage.sqlite_recovery_confirmation import (
    WriteRecoveryConfirmationTransition,
    prepare_recovery_confirmation_schema,
    read_recovery_confirmation_requests,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:01.000000+00:00")


def proposal(fingerprint="target-a"):
    return RecoveryConfirmationProposal(
        "episode-a",
        "blind.a",
        "position",
        Location("room", room_id="living"),
        (("position", "0.5"),),
        fingerprint,
    )


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_recovery_confirmation_schema)
    return result


def test_open_replay_terminal_replay_and_restart_trace(tmp_path):
    durable = writer(tmp_path / "confirmation.db")
    try:
        owner = RecoveryConfirmationOwner(run_id="run-a")
        opening = owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=WHEN,
            monotonic_ns=0,
        )
        assert opening is not None
        write = WriteRecoveryConfirmationTransition(opening)
        assert durable.run(write) is True
        assert durable.run(write) is False
        owner.commit(opening)
        closing = owner.begin_outcome(
            "already_satisfied",
            channel=("blind.a", "position"),
            generation_fingerprint="gen-a",
            now=LATER,
            monotonic_ns=1_000_000_000,
        )
        assert closing is not None
        assert durable.run(WriteRecoveryConfirmationTransition(closing)) is True
        assert durable.run(WriteRecoveryConfirmationTransition(closing)) is False
        restored = durable.run(read_recovery_confirmation_requests)
        assert len(restored) == 1 and restored[0].request.state == "cancelled"
        assert restored[0].proposal == proposal()
    finally:
        durable.close()


def test_changed_replay_of_open_identity_is_rejected(tmp_path):
    durable = writer(tmp_path / "confirmation.db")
    try:
        owner = RecoveryConfirmationOwner(run_id="run-a")
        opening = owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=WHEN,
            monotonic_ns=0,
        )
        assert opening is not None
        durable.run(WriteRecoveryConfirmationTransition(opening))
        with pytest.raises(ValueError, match="stale"):
            durable.run(WriteRecoveryConfirmationTransition(replace(opening, occurred_at=LATER)))
    finally:
        durable.close()


def test_terminal_without_open_rejected_and_open_unique_per_episode_channel(tmp_path):
    path = tmp_path / "confirmation.db"
    durable = writer(path)
    try:
        first_owner = RecoveryConfirmationOwner(run_id="run-a")
        opening = first_owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=WHEN,
            monotonic_ns=0,
        )
        assert opening is not None
        first_owner.commit(opening)
        closing = first_owner.begin_outcome(
            "inadmissible",
            channel=("blind.a", "position"),
            generation_fingerprint="gen-a",
            now=LATER,
            monotonic_ns=1,
        )
        assert closing is not None
        with pytest.raises(ValueError, match="no open"):
            durable.run(WriteRecoveryConfirmationTransition(closing))
    finally:
        durable.close()

    durable = writer(path)
    try:
        durable.run(WriteRecoveryConfirmationTransition(opening))
        second = RecoveryConfirmationOwner(run_id="run-b").begin_outcome(
            proposal("target-b"),
            generation_fingerprint="gen-a",
            now=WHEN,
            monotonic_ns=0,
        )
        assert second is not None
        with pytest.raises(sqlite3.IntegrityError):
            durable.run(WriteRecoveryConfirmationTransition(second))
    finally:
        durable.close()


def test_corrupt_envelope_denies_restoration(tmp_path):
    path = tmp_path / "confirmation.db"
    durable = writer(path)
    owner = RecoveryConfirmationOwner(run_id="run-a")
    opening = owner.begin_outcome(
        proposal(),
        generation_fingerprint="gen-a",
        now=WHEN,
        monotonic_ns=0,
    )
    assert opening is not None
    durable.run(WriteRecoveryConfirmationTransition(opening))
    durable.close()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "UPDATE recovery_confirmation_requests_v1 SET envelope_bytes = ?",
            (b'{"request":{},"request":{}}',),
        )
    durable = writer(path)
    try:
        with pytest.raises(ValueError, match="Duplicate"):
            durable.run(read_recovery_confirmation_requests)
    finally:
        durable.close()
