"""Critical-entity checkpoint replacement is bounded, selective and atomic."""

import sqlite3

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    PreparedCriticalCheckpointEntries,
    ReplaceCriticalCheckpointEntries,
    prepare_critical_checkpoint_entries,
    prepare_critical_entity_checkpoint,
    prepare_recovery_checkpoint_schema,
    read_critical_checkpoint_entries,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")
LATER = EvidenceInstant("2026-10-22T12:00:00.000001+00:00")


def writer(path):
    result = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    result.run(prepare_recovery_checkpoint_schema)
    return result


def stored(path):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT entity_id, envelope_bytes FROM recovery_checkpoint_entities_v1 ORDER BY entity_id"
        ).fetchall()


def test_prepared_entry_is_detached_and_bounded():
    original = {"state": "on", "attributes": {"brightness": 42}}
    entry = prepare_critical_entity_checkpoint("light.hall", original)
    original["state"] = "off"
    assert b'"on"' in entry.envelope_bytes
    assert b'"off"' not in entry.envelope_bytes
    with pytest.raises(ValueError, match="8 KiB"):
        prepare_critical_entity_checkpoint("light.hall", {"state": "x" * 8180})


def test_invalid_projection_omits_only_that_entity_and_deletes_stale_baseline(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        first = prepare_critical_checkpoint_entries(
            ("light.a", "light.b"), {"light.a": {"state": "on"}, "light.b": {"state": "off"}}
        )
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, first))
        second = prepare_critical_checkpoint_entries(
            ("light.a", "light.b"),
            {"light.a": {"state": "ready"}, "light.b": {"state": "x" * 9000}},
        )
        assert second.omitted_entity_ids == ("light.b",)
        durable.run(ReplaceCriticalCheckpointEntries(LATER, second))
        assert [row[0] for row in stored(path)] == ["light.a"]
        assert b"ready" in stored(path)[0][1]
        result = durable.run(read_critical_checkpoint_entries)
        assert result is not None
        assert result.completed_at == LATER
        assert [entity_id for entity_id, _ in result.entities] == ["light.a"]
        assert result.entities[0][1].value["state"] == "ready"
    finally:
        durable.close()


def test_missing_allowed_entity_has_no_checkpoint_baseline():
    prepared = prepare_critical_checkpoint_entries(
        ("light.a", "light.b"), {"light.a": {"state": "on"}}
    )
    assert [entry.entity_id for entry in prepared.entries] == ["light.a"]
    assert prepared.omitted_entity_ids == ("light.b",)


def test_rejects_allowlist_escape_and_duplicate_ids():
    with pytest.raises(ValueError, match="outside critical allowlist"):
        prepare_critical_checkpoint_entries(("light.a",), {"light.b": {"state": "on"}})
    with pytest.raises(ValueError, match="distinct"):
        prepare_critical_checkpoint_entries(("light.a", "light.a"), {})
    with pytest.raises(ValueError, match="nonempty"):
        prepare_critical_checkpoint_entries(("",), {})
    with pytest.raises(ValueError, match="canonical entity order"):
        PreparedCriticalCheckpointEntries(
            (
                prepare_critical_entity_checkpoint("light.b", {}),
                prepare_critical_entity_checkpoint("light.a", {}),
            ),
            (),
        )


def test_failed_replacement_rolls_back_all_entries(tmp_path):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        first = prepare_critical_checkpoint_entries(("light.a",), {"light.a": {"state": "on"}})
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, first))
        before = stored(path)
        second = prepare_critical_checkpoint_entries(("light.b",), {"light.b": {"state": "off"}})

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
        current = prepare_critical_checkpoint_entries(("light.a",), {"light.a": {"state": "on"}})
        changed = prepare_critical_checkpoint_entries(("light.a",), {"light.a": {"state": "off"}})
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
            ReplaceCriticalCheckpointEntries(
                EvidenceInstant("bad"), prepare_critical_checkpoint_entries((), {})
            )
    finally:
        connection.close()


@pytest.mark.parametrize(
    "corrupt_bytes",
    [
        b'{"entity_id":"light.a","projection":{"state":"on","state":"off"}}',
        b'{"entity_id":"light.b","projection":{"state":"on"}}',
        b'{"entity_id":"light.a","projection":{"state":NaN}}',
        b"not json",
    ],
)
def test_corrupt_checkpoint_entry_denies_the_whole_snapshot(tmp_path, corrupt_bytes):
    path = tmp_path / "checkpoint.db"
    durable = writer(path)
    try:
        prepared = prepare_critical_checkpoint_entries(("light.a",), {"light.a": {"state": "on"}})
        durable.run(ReplaceCriticalCheckpointEntries(WHEN, prepared))
        with sqlite3.connect(path) as connection:
            connection.execute(
                "UPDATE recovery_checkpoint_entities_v1 SET envelope_bytes = ? WHERE entity_id = 'light.a'",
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
    entry = prepare_critical_entity_checkpoint("sensor.one", projection)
    baseline = entry.envelope_bytes
    values["later"] = "mutation"
    assert entry.envelope_bytes == baseline
