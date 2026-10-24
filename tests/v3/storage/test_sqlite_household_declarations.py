"""Panel declaration audit is durable, atomic and revision checked."""

from dataclasses import replace
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.guest_stay import HouseholdDeclaration
from custom_components.heima.v3.storage.sqlite_household_declarations import (
    WriteHouseholdDeclaration,
    prepare_household_declaration_schema,
    read_current_household_declarations,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = EvidenceInstant("2026-10-24T10:00:00.000000+00:00")
MIDDLE = EvidenceInstant("2026-10-24T11:00:00.000000+00:00")
END = EvidenceInstant("2026-10-24T12:00:00.000000+00:00")


def _declaration(declaration_id="d1", fact_type="household.guest_stay"):
    return HouseholdDeclaration(
        declaration_id,
        fact_type,
        START,
        END if fact_type == "household.planned_absence" else None,
        ("bed",) if fact_type == "household.guest_stay" else (),
        "user.alex",
        1,
    )


def _writer(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=5000)
    writer.run(prepare_household_declaration_schema)
    return writer


def test_create_replay_restart_and_end_keep_one_current_projection(tmp_path):
    path = tmp_path / "household.sqlite3"
    initial = _declaration()
    create = WriteHouseholdDeclaration("op-create", initial)
    writer = _writer(path)
    try:
        assert writer.run(create).inserted is True
        assert writer.run(create).inserted is False
        assert writer.run(
            lambda connection: read_current_household_declarations(connection, at=START)
        ) == (initial,)
    finally:
        writer.close()
    writer = _writer(path)
    try:
        assert writer.run(
            lambda connection: read_current_household_declarations(connection, at=MIDDLE)
        ) == (initial,)
        ended = replace(initial, end=MIDDLE, revision=2)
        finish = WriteHouseholdDeclaration("op-end", ended, initial, "user.admin")
        assert writer.run(finish).inserted is True
        assert writer.run(finish).inserted is False
        assert (
            writer.run(
                lambda connection: read_current_household_declarations(connection, at=MIDDLE)
            )
            == ()
        )
    finally:
        writer.close()
    with connect(path) as connection:
        assert connection.execute(
            "SELECT action, actor_ref, revision FROM household_declaration_audit_v1 ORDER BY revision"
        ).fetchall() == [("declare", "user.alex", 1), ("end", "user.admin", 2)]


def test_planned_absence_expires_without_a_spurious_current_declaration(tmp_path):
    writer = _writer(tmp_path / "absence.sqlite3")
    try:
        writer.run(
            WriteHouseholdDeclaration("op-absence", _declaration("d2", "household.planned_absence"))
        )
        assert (
            len(
                writer.run(
                    lambda connection: read_current_household_declarations(connection, at=MIDDLE)
                )
            )
            == 1
        )
        assert (
            writer.run(lambda connection: read_current_household_declarations(connection, at=END))
            == ()
        )
    finally:
        writer.close()


@pytest.mark.parametrize("change", ["different_request", "same_id", "stale_end"])
def test_conflicts_roll_back_without_changing_audited_declaration(tmp_path, change):
    path = tmp_path / "conflict.sqlite3"
    writer = _writer(path)
    initial = _declaration()
    try:
        writer.run(WriteHouseholdDeclaration("op-create", initial))
        if change == "different_request":
            conflicting = WriteHouseholdDeclaration("op-create", _declaration("d2"))
        elif change == "same_id":
            conflicting = WriteHouseholdDeclaration("op-other", initial)
        else:
            first_end = replace(initial, end=MIDDLE, revision=2)
            writer.run(WriteHouseholdDeclaration("op-first-end", first_end, initial, "user.admin"))
            later = EvidenceInstant("2026-10-24T11:30:00.000000+00:00")
            stale = replace(initial, end=later, revision=2)
            conflicting = WriteHouseholdDeclaration("op-end", stale, initial, "user.admin")
        with pytest.raises(ValueError):
            writer.run(conflicting)
    finally:
        writer.close()
    with connect(path) as connection:
        expected = 2 if change == "stale_end" else 1
        assert connection.execute(
            "SELECT count(*) FROM household_declaration_audit_v1"
        ).fetchone() == (expected,)


def test_schema_and_reads_require_explicit_worker_transaction(tmp_path):
    with connect(tmp_path / "transaction.sqlite3", autocommit=True) as connection:
        with pytest.raises(RuntimeError, match="transaction"):
            prepare_household_declaration_schema(connection)


@given(st.integers(min_value=1, max_value=25))
def test_property_latest_revision_filters_each_independent_active_declaration(count):
    with TemporaryDirectory() as directory:
        writer = _writer(Path(directory) / "many.sqlite3")
        try:
            for index in range(count):
                writer.run(WriteHouseholdDeclaration(f"op-{index}", _declaration(f"d{index}")))
            active = writer.run(
                lambda connection: read_current_household_declarations(connection, at=MIDDLE)
            )
            assert len(active) == count
            assert {item.declaration_id for item in active} == {
                f"d{index}" for index in range(count)
            }
        finally:
            writer.close()
