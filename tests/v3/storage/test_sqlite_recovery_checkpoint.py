"""Critical-entity checkpoint replacement is bounded, selective and atomic."""

import sqlite3
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.contracts.recovery_view import (
    RecoveryFacetBaseline,
    RecoveryTargetSnapshot,
)
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    PreparedCriticalCheckpointEntries,
    ReplaceCriticalCheckpointEntries,
    invalidate_recovery_targets_for_generation,
    prepare_critical_checkpoint_entries,
    prepare_critical_entity_checkpoint,
    prepare_recovery_checkpoint_schema,
    prepare_recovery_target_checkpoint,
    read_critical_checkpoint_entries,
    read_recovery_target_snapshots,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:00.000001+00:00")


def member(member_key):
    return RecoveryObservationMember(member_key, "sensor")


def make_entry(member_key, projection):
    return prepare_critical_entity_checkpoint(member(member_key), projection)


def make_prepared(allowed, projections):
    observation_set = build_recovery_observation_set(
        "generation-1", tuple(member(member_key) for member_key in allowed)
    )
    return prepare_critical_checkpoint_entries(
        observation_set,
        {member(member_key): projection for member_key, projection in projections.items()},
    )


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_recovery_checkpoint_schema)
    return result


def stored(path):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT member_key, envelope_bytes FROM recovery_checkpoint_entities_v2 ORDER BY member_key"
        ).fetchall()


@pytest.mark.parametrize(
    ("candidate", "retained"),
    [
        ({("light.a", "main"): ("fp-old", "reconcile")}, True),
        ({("light.a", "main"): ("fp-new", "reconcile")}, False),
        ({("light.a", "main"): ("fp-old", "require_confirmation")}, False),
        ({}, False),
    ],
)
def test_generation_commit_invalidates_only_incompatible_durable_targets(
    tmp_path, candidate, retained
):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    target = RecoveryTargetSnapshot(
        "light.a",
        "main",
        "light.kitchen",
        "light.state.v1",
        (RecoveryFacetBaseline("on", "true", WHEN, "direct", None, None, "admin_command"),),
        "reconcile",
        "fp-old",
    )
    stale_other_channel = replace(target, actuator_id="light.b", entity_id="light.bedroom")
    try:
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, make_prepared((), {})))
        durable.run(
            lambda connection: connection.execute(
                "INSERT INTO recovery_checkpoint_targets_v1 VALUES (?, ?, ?)",
                ("light.a", "main", prepare_recovery_target_checkpoint(target).envelope_bytes),
            ).close()
        )
        durable.run(
            lambda connection: connection.execute(
                "INSERT INTO recovery_checkpoint_targets_v1 VALUES (?, ?, ?)",
                (
                    "light.b",
                    "main",
                    prepare_recovery_target_checkpoint(stale_other_channel).envelope_bytes,
                ),
            ).close()
        )
        durable.run(
            lambda connection: invalidate_recovery_targets_for_generation(connection, candidate)
        )
        assert durable.run(read_recovery_target_snapshots) == ((target,) if retained else ())
    finally:
        durable.close()


def test_prepared_entry_is_detached_and_bounded():
    original = {"state": "on", "attributes": {"brightness": 42}}
    entry = make_entry("light.hall", original)
    original["state"] = "off"
    assert b'"on"' in entry.envelope_bytes
    assert b'"off"' not in entry.envelope_bytes
    with pytest.raises(ValueError, match="8 KiB"):
        make_entry("light.hall", {"state": "x" * 8180})


def test_invalid_projection_omits_only_that_entity_and_deletes_stale_baseline(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        first = make_prepared(
            ("light.a", "light.b"), {"light.a": {"state": "on"}, "light.b": {"state": "off"}}
        )
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, first))
        second = make_prepared(
            ("light.a", "light.b"),
            {"light.a": {"state": "ready"}, "light.b": {"state": "x" * 9000}},
        )
        assert second.omitted_members == (member("light.b"),)
        durable.run(ReplaceCriticalCheckpointEntries(LATER, second))
        assert [row[0] for row in stored(path)] == ["light.a"]
        assert b"ready" in stored(path)[0][1]
        result = durable.run(read_critical_checkpoint_entries)
        assert result is not None
        assert result.completed_at == LATER
        assert [member_value.member_key for member_value, _ in result.entities] == ["light.a"]
        assert result.entities[0][1].value["state"] == "ready"
        assert result.for_observation_set(second.observation_set) == result.entities
        assert result.for_observation_set(first.observation_set) == result.entities
        changed_set = build_recovery_observation_set("generation-2", second.observation_set.members)
        assert result.for_observation_set(changed_set) is None
        removed_set = build_recovery_observation_set("generation-1", (member("light.a"),))
        assert result.for_observation_set(removed_set) is None
        expanded_set = build_recovery_observation_set(
            "generation-1", second.observation_set.members + (member("light.c"),)
        )
        assert result.for_observation_set(expanded_set) is None
    finally:
        durable.close()


def test_missing_allowed_entity_has_no_checkpoint_baseline():
    prepared = make_prepared(("light.a", "light.b"), {"light.a": {"state": "on"}})
    assert [entry.member.member_key for entry in prepared.entries] == ["light.a"]
    assert prepared.omitted_members == (member("light.b"),)


def test_prior_development_schema_cannot_be_mistaken_for_new_observation_set(tmp_path):
    path = tmp_path / "checkpoint.db"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE recovery_checkpoint_v1 (slot INTEGER PRIMARY KEY, completed_at TEXT)"
        )
        connection.execute("INSERT INTO recovery_checkpoint_v1 VALUES (1, ?)", (WHEN,))
    durable = writer(path)
    try:
        assert durable.run(read_critical_checkpoint_entries) is None
        prepared = make_prepared(("light.a",), {"light.a": {"state": "on"}})
        durable.run(ReplaceCriticalCheckpointEntries(LATER, prepared))
        restored = durable.run(read_critical_checkpoint_entries)
        assert restored is not None
        assert restored.for_observation_set(prepared.observation_set) == restored.entities
    finally:
        durable.close()


def test_rejects_allowlist_escape_and_duplicate_ids():
    with pytest.raises(ValueError, match="outside recovery observation set"):
        make_prepared(("light.a",), {"light.b": {"state": "on"}})
    with pytest.raises(ValueError, match="unique"):
        make_prepared(("light.a", "light.a"), {})
    with pytest.raises(ValueError, match="nonempty"):
        make_prepared(("",), {})
    with pytest.raises(ValueError, match="canonical member order"):
        PreparedCriticalCheckpointEntries(
            build_recovery_observation_set("generation-1", (member("light.a"), member("light.b"))),
            (
                make_entry("light.b", {}),
                make_entry("light.a", {}),
            ),
            (),
        )


def test_failed_replacement_rolls_back_all_entries(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        first = make_prepared(("light.a",), {"light.a": {"state": "on"}})
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, first))
        before = stored(path)
        second = make_prepared(("light.b",), {"light.b": {"state": "off"}})

        def fail_after_replacement(connection):
            ReplaceCriticalCheckpointEntries(LATER, second)(connection)
            raise RuntimeError("simulated checkpoint failure")

        with pytest.raises(RuntimeError, match="simulated"):
            durable.run(fail_after_replacement)
        assert stored(path) == before
    finally:
        durable.close()


def test_replay_is_exact_and_older_checkpoint_cannot_replace_newer(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        current = make_prepared(("light.a",), {"light.a": {"state": "on"}})
        changed = make_prepared(("light.a",), {"light.a": {"state": "off"}})
        durable.run(ReplaceCriticalCheckpointEntries(LATER, current))
        baseline = stored(path)
        durable.run(ReplaceCriticalCheckpointEntries(LATER, current))
        assert stored(path) == baseline
        with pytest.raises(ValueError, match="different content"):
            durable.run(ReplaceCriticalCheckpointEntries(LATER, changed))
        durable.close()
        durable = writer(path)
        with pytest.raises(ValueError, match="move backward"):
            durable.run(ReplaceCriticalCheckpointEntries(WHEN, changed))
        assert stored(path) == baseline
    finally:
        durable.close()


def test_checkpoint_requires_explicit_transaction_and_canonical_time():
    connection = sqlite3.connect(":memory:")
    try:
        with pytest.raises(RuntimeError, match="transaction"):
            prepare_recovery_checkpoint_schema(connection)
        with pytest.raises(RuntimeError, match="transaction"):
            read_critical_checkpoint_entries(connection)
        with pytest.raises(ValueError, match="six fractional digits"):
            ReplaceCriticalCheckpointEntries(EvidenceInstant("bad"), make_prepared((), {}))
    finally:
        connection.close()


@pytest.mark.parametrize(
    "corrupt_bytes",
    [
        b'{"member":{"kind":"sensor","member_key":"light.a"},"projection":{"state":"on","state":"off"}}',
        b'{"member":{"kind":"sensor","member_key":"light.b"},"projection":{"state":"on"}}',
        b'{"member":{"kind":"sensor","member_key":"light.a"},"projection":{"state":NaN}}',
        b"not json",
    ],
)
def test_corrupt_checkpoint_entry_denies_the_whole_snapshot(tmp_path, corrupt_bytes):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        prepared = make_prepared(("light.a",), {"light.a": {"state": "on"}})
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, prepared))
        with sqlite3.connect(path) as connection:
            connection.execute(
                "UPDATE recovery_checkpoint_entities_v2 SET envelope_bytes = ? WHERE member_key = 'light.a'",
                (corrupt_bytes,),
            )
        with pytest.raises(ValueError):
            durable.run(read_critical_checkpoint_entries)
    finally:
        durable.close()


@settings(max_examples=40, deadline=None)
@given(st.dictionaries(st.text(min_size=1, max_size=10), st.text(max_size=20), max_size=10))
def test_valid_small_projections_never_alias_input(values):
    projection = {"values": values}
    entry = make_entry("sensor.one", projection)
    baseline = entry.envelope_bytes
    values["later"] = "mutation"
    assert entry.envelope_bytes == baseline
