"""Windowed diagnostics select only committed facts and preserve stored JSON."""

import json
from datetime import UTC, datetime, timedelta

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.storage.history_record_selection import prepare_history_query_index
from custom_components.heima.v3.storage.read_diagnostics_records import (
    DIAGNOSTICS_RECORDS_SQL,
    read_diagnostics_records,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter


def test_windowed_records_filter_commit_type_and_inclusive_boundaries(tmp_path):
    owner = SQLiteTransactionWriter(tmp_path / "diagnostics.db", busy_timeout_ms=0)
    base = datetime(2026, 12, 4, tzinfo=UTC)

    def at(offset):
        return format_instant(base + timedelta(seconds=offset))

    def seed(connection):
        prepare_cycle_batch_schema(connection)
        prepare_history_query_index(connection)
        rows = [
            ("state", "reaction.decision.light", 0, True),
            ("event", "actuator.apply_outcome", 1, True),
            ("event", "manual_hold.lifecycle", 2, True),
            ("event", "system.health", 3, True),
            ("state", "reaction.decision.other", 10, True),
            ("event", "actuator.apply_outcome", -1, True),
            ("event", "actuator.apply_outcome", 11, True),
            ("event", "actuator.apply_outcome", 4, False),
            ("state", "reaction.decisionX", 5, True),
            ("state", "reaction.decision.", 8, True),
            ("event", "another.type", 6, True),
            ("state", "actuator.apply_outcome", 7, True),
        ]
        for ordinal, (kind, fact_type, offset, committed) in enumerate(rows, 1):
            fact = {
                "fact_type": fact_type,
                "when": at(offset),
                "where": {"scope": "casa"},
                "value": ordinal,
            }
            connection.execute(
                "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
                ("run", ordinal, 1, kind, json.dumps({"fact": fact}).encode()),
            )
            if committed:
                connection.execute(
                    "INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)",
                    ("run", ordinal, at(offset)),
                )

    owner.run(seed)
    selected = owner.run(lambda connection: read_diagnostics_records(connection, at(0), at(10)))
    assert [row["when"] for row in selected["decisions"]] == [at(0), at(10)]
    assert [row["when"] for row in selected["apply_outcomes"]] == [at(1)]
    assert [row["when"] for row in selected["holds"]] == [at(2)]
    assert [row["when"] for row in selected["runtime_errors"]] == [at(3)]
    assert selected["decisions"][0]["value"] == 1
    owner.close()


def test_decision_query_uses_fact_type_range_index(tmp_path):
    owner = SQLiteTransactionWriter(tmp_path / "diagnostics.db", busy_timeout_ms=0)

    def explain(connection):
        prepare_cycle_batch_schema(connection)
        prepare_history_query_index(connection)
        return [
            row[3]
            for row in connection.execute(
                "EXPLAIN QUERY PLAN " + DIAGNOSTICS_RECORDS_SQL,
                ("2026-12-03T00:00:00Z", "2026-12-04T00:00:00Z"),
            )
        ]

    plan = owner.run(explain)
    owner.close()
    fact_searches = [row for row in plan if "SEARCH f USING INDEX" in row]
    assert fact_searches
    assert all("(kind=?)" not in row for row in fact_searches)
    assert any("kind=? AND <expr>>? AND <expr><?" in row for row in fact_searches)
