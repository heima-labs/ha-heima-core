"""Only first fresh, comparable member reads affect power-pattern evidence."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.recovery_first_reads import RecoveryFirstReads
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    ReplaceCriticalCheckpointEntries,
    prepare_critical_checkpoint_entries,
    prepare_recovery_checkpoint_schema,
    read_critical_checkpoint_entries,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
MEMBERS = tuple(RecoveryObservationMember(f"sensor.{index}", "sensor") for index in range(4))
OBSERVATION_SET = build_recovery_observation_set("generation-a", MEMBERS)


def stored_checkpoint(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        writer.run(prepare_recovery_checkpoint_schema)
        prepared = prepare_critical_checkpoint_entries(
            OBSERVATION_SET,
            {member: {"state": "off"} for member in MEMBERS[:3]},
        )
        writer.run(ReplaceCriticalCheckpointEntries(WHEN, prepared))
        return writer.run(read_critical_checkpoint_entries)
    finally:
        writer.close()


def test_first_read_comparison_uses_only_matched_durable_baselines(tmp_path):
    stored = stored_checkpoint(tmp_path / "checkpoint.db")
    owner = RecoveryFirstReads(OBSERVATION_SET, stored)
    owner.observe_first_read(MEMBERS[0], True, {"state": "off"})
    owner.observe_first_read(MEMBERS[1], True, {"state": "on"})
    owner.observe_first_read(MEMBERS[2], False, None)
    owner.observe_first_read(MEMBERS[3], True, {"state": "changed"})
    assert owner.baselined_members == frozenset(MEMBERS[:3])
    assert owner.unavailable_or_changed_at_first_read == frozenset(MEMBERS[1:3])
    assert (owner.baselined_count, owner.affected_or_unread_count) == (3, 2)
    owner.observe_first_read(MEMBERS[0], True, {"state": "later"})
    assert owner.unavailable_or_changed_at_first_read == frozenset(MEMBERS[1:3])


def test_missing_or_mismatched_checkpoint_has_no_baselines(tmp_path):
    stored = stored_checkpoint(tmp_path / "checkpoint.db")
    changed_set = build_recovery_observation_set("generation-b", MEMBERS)
    owner = RecoveryFirstReads(changed_set, stored)
    owner.observe_first_read(MEMBERS[0], False, None)
    assert not owner.baselined_members
    assert not owner.unavailable_or_changed_at_first_read
    assert not RecoveryFirstReads(OBSERVATION_SET, None).baselined_members


def test_uncomparable_current_projection_does_not_claim_difference(tmp_path):
    stored = stored_checkpoint(tmp_path / "checkpoint.db")
    owner = RecoveryFirstReads(OBSERVATION_SET, stored)
    owner.observe_first_read(MEMBERS[0], True, None)
    owner.observe_first_read(MEMBERS[1], True, {"state": object()})
    assert owner.unavailable_or_changed_at_first_read == frozenset({MEMBERS[2]})
    assert (owner.baselined_count, owner.affected_or_unread_count) == (3, 1)
    owner.observe_first_read(MEMBERS[2], True, {"state": "off"})
    assert not owner.unavailable_or_changed_at_first_read


def test_unread_baselined_member_is_unavailable_at_startup_timeout(tmp_path):
    stored = stored_checkpoint(tmp_path / "checkpoint.db")
    owner = RecoveryFirstReads(OBSERVATION_SET, stored)
    for member in MEMBERS[:2]:
        owner.observe_first_read(member, True, {"state": "off"})
    assert owner.unavailable_or_changed_at_first_read == frozenset({MEMBERS[2]})


def test_durable_checkpoint_survives_reopen_for_first_read(tmp_path):
    path = tmp_path / "checkpoint.db"
    stored_checkpoint(path)
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        stored = read_critical_checkpoint_entries(connection)
        connection.commit()
    owner = RecoveryFirstReads(OBSERVATION_SET, stored)
    owner.observe_first_read(MEMBERS[0], True, {"state": "on"})
    owner.observe_first_read(MEMBERS[1], True, {"state": "off"})
    owner.observe_first_read(MEMBERS[2], True, {"state": "off"})
    assert owner.unavailable_or_changed_at_first_read == frozenset({MEMBERS[0]})


@settings(max_examples=20, deadline=None)
@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=8), min_size=1, max_size=12))
def test_later_values_cannot_rewrite_first_read_evidence(later_values):
    with TemporaryDirectory() as directory:
        stored = stored_checkpoint(Path(directory) / "checkpoint.db")
        owner = RecoveryFirstReads(OBSERVATION_SET, stored)
        owner.observe_first_read(MEMBERS[0], True, {"state": "off"})
        for later in later_values:
            owner.observe_first_read(MEMBERS[0], True, {"state": later})
        assert MEMBERS[0] not in owner.unavailable_or_changed_at_first_read
