"""Synthetic offline I7 audit: durable rows, gaps, chains and read boundary."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import (
    build_house_fact,
    house_fact_canonical_bytes,
)
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.sqlite_clock_gaps import prepare_clock_gap_schema
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import prepare_queue_loss_schema
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import prepare_source_age_gap_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from scripts import v3_audit_offline


def at(second: int = 0) -> str:
    return format_instant(datetime(2026, 11, 16, tzinfo=UTC) + timedelta(seconds=second))


def source(
    kind: str = "system", source_id: str = "test.audit", correlation: str = "cycle"
) -> FactSource:
    return FactSource(kind, source_id, actor_type="heima", correlation_id=correlation)


def item(
    cycle: int,
    ordinal: int,
    second: int,
    *,
    kind: str = "state",
    value: object = "on",
    fact_type: str = "signal",
    src: FactSource | None = None,
    available: bool = True,
):
    fact = build_house_fact(
        fact_type=fact_type,
        value=value,
        where=Location("casa"),
        when=at(second),
        source=src or source(),
        confidence=1 if available else None,
        available=available,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), kind)


def database(path: Path) -> None:
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def schema(db: sqlite3.Connection) -> None:
        prepare_cycle_batch_schema(db)
        prepare_continuity_watermark_schema(db)
        prepare_process_interruption_schema(db)
        prepare_clock_gap_schema(db)
        prepare_queue_loss_schema(db)
        prepare_global_queue_loss_schema(db)
        prepare_global_queue_closure_schema(db)
        prepare_source_age_gap_schema(db)
        prepare_retention_marker_schema(db)
        prepare_retention_time_floor_schema(db)

    writer.run(schema)
    writer.close()


def write(
    path: Path, cycle: int, items: tuple = (), *, run: str = "run", second: int | None = None
) -> None:
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        CycleFactBatchWrite(
            run, CycleCommitMarker(cycle, at(cycle if second is None else second)), items
        )
    )
    writer.close()


def audit(path: Path, start: int = 0, end: int = 10):
    with sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        return v3_audit_offline.audit(
            db, v3_audit_offline.HistoryInterval(at(start), at(end), True, False)
        )


def raw_fact(
    path: Path, pending, *, run: str = "run", cycle: int | None = None, ordinal: int | None = None
) -> None:
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            (
                run,
                cycle or pending.candidate.order.cycle_id,
                ordinal or pending.candidate.order.ordinal,
                pending.candidate.kind,
                pending.encoded,
            ),
        )


def decision_value() -> dict[str, object]:
    return {
        "reaction_id": "r",
        "reaction_descriptor_id": "routine.actuation_bundle",
        "configuration_generation_id": "g",
        "reaction_activation_id": "a",
        "execution_mode": "automatic",
        "outcome": "eligible",
        "evaluation_reason_codes": [],
        "suppression_reason_codes": [],
        "failed_guard_capabilities": [],
        "admission": "admitted",
        "admission_suppression_codes": [],
    }


def target_value(step: str = "step", phase: str = "decision") -> dict[str, object]:
    decision = phase == "decision"
    return {
        "event_id": sha256(canonical_json_bytes([step, phase])).hexdigest(),
        "phase": phase,
        "apply_step_id": step,
        "reaction_id": "r",
        "configuration_generation_id": "g",
        "reaction_activation_id": "a",
        "actuator_id": "light",
        "controlled_channel": "power",
        "target_contract_id": "light_state_target_v1" if decision else None,
        "targeted_facets": ["power"] if decision else [],
        "expected_facets": {"power": "true"} if decision else {},
        "matcher_id": "light_state_v1.power.eq.v1" if decision else None,
        "decision_kind": "dispatched" if decision else None,
        "linked_edge_id": None,
        "close_reason": "observation_break" if phase == "closed" else None,
    }


def test_empty_cycle_counts_and_read_only_deterministic(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    write(path, 2, (item(2, 1, 2), item(2, 2, 2, kind="event", fact_type="signal.event")))
    before = path.read_bytes()
    args = ["--db", str(path), "--from", at(0), "--to", at(10)]
    assert v3_audit_offline.main(args) == 0
    first = capsys.readouterr().out
    assert v3_audit_offline.main(args) == 0
    second = capsys.readouterr().out
    assert first == second and path.read_bytes() == before
    report = json.loads(first)
    assert report["schema_version"] == 1
    assert report["interval"] == {
        "from": at(0),
        "to": at(10),
        "include_start": True,
        "include_end": False,
    }
    assert report["database_integrity"] == "ok"
    assert report["validation_scope"] == (
        "Envelope-level for other fact types; typed decision and target values only."
    )
    assert report["claim_status"] == {
        "signal": "unverified_staged_claim",
        "signal.event": "unverified_staged_claim",
    }
    assert report["counts"]["empty_marked_cycles"] == 1
    assert report["counts"]["accepted_facts"] == 2
    assert report["counts"]["markers"] == 2
    assert report["counts"]["findings"] == 0
    assert report["counts"]["fact_type"] == {"signal": 1, "signal.event": 1}
    assert report["counts"]["kind"] == {"event": 1, "state": 1}
    assert report["counts"]["run_id"] == {"run": 2}
    assert report["provenance"]["kind"] == {"system": 2}
    assert report["provenance"]["source_id"] == {"test.audit": 2}
    assert report["provenance"]["correlation_id"] == {"cycle": 2}
    assert report["provenance"]["configuration_fingerprint"] == {"<none>": 2}
    assert report["continuity_evidence"]["status"] == "incomplete_or_uncertain"
    assert "continuity_metadata_unknown" in report["continuity_evidence"]["reason_names"]
    assert "Trailing ordinals" in report["limits"][0]
    assert "failed cross-cycle re-emission" in report["limits"][1]
    assert "pre-retention events" in report["limits"][2]


def test_backup_copy_reads_without_sidecars(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source_path = tmp_path / "source.db"
    copy_path = tmp_path / "copy.db"
    database(source_path)
    write(source_path, 1, (item(1, 1, 1),))
    with sqlite3.connect(source_path) as source_db, sqlite3.connect(copy_path) as copy_db:
        source_db.backup(copy_db)
    before = copy_path.read_bytes()
    assert v3_audit_offline.main(["--db", str(copy_path), "--from", at(0), "--to", at(10)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["counts"]["accepted_facts"] == 1
    assert copy_path.read_bytes() == before
    assert not Path(f"{copy_path}-wal").exists()
    assert not Path(f"{copy_path}-shm").exists()


def test_copy_with_wal_reads_committed_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source_path = tmp_path / "source.db"
    copy_path = tmp_path / "copy.db"
    database(source_path)
    with sqlite3.connect(source_path) as source_db:
        source_db.execute("PRAGMA wal_autocheckpoint=0")
        pending = item(1, 1, 1)
        source_db.execute("INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)", ("run", 1, at(1)))
        source_db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 1, "state", pending.encoded),
        )
        source_db.commit()
        for suffix in ("", "-wal", "-shm"):
            copyfile(Path(f"{source_path}{suffix}"), Path(f"{copy_path}{suffix}"))
        db_before = copy_path.read_bytes()
        wal_before = Path(f"{copy_path}-wal").read_bytes()
        assert v3_audit_offline.main(["--db", str(copy_path), "--from", at(0), "--to", at(10)]) == 0
        report = json.loads(capsys.readouterr().out)
        assert report["counts"]["accepted_facts"] == 1
        assert report["counts"]["markers"] == 1
        assert copy_path.read_bytes() == db_before
        assert Path(f"{copy_path}-wal").read_bytes() == wal_before


def test_single_marked_empty_cycle(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    assert audit(path)["counts"]["empty_marked_cycles"] == 1


def test_interval_endpoints_and_unavailable_decision(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    write(
        path,
        1,
        (
            item(1, 1, 0),
            item(
                1,
                2,
                5,
                fact_type="reaction.decision." + digest,
                value=None,
                available=False,
                src=source(source_id="layer5.reaction_decision"),
            ),
            item(1, 3, 10),
        ),
    )
    report = audit(path, 0, 10)
    assert report["counts"]["accepted_facts"] == 2
    assert report["counts"]["rejected_rows"] == 0


def test_rejected_rows_never_count_and_row_invariants(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1),))
    bad = item(1, 2, 1)
    with sqlite3.connect(path) as db:
        envelope = json.loads(bad.encoded)
        envelope["fact"]["how"]["source"]["kind"] = "test"
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 2, "state", canonical_json_bytes(envelope)),
        )
    raw_fact(path, item(4, 1, 4), cycle=3)
    raw_fact(path, item(1, 4, 2), ordinal=3)
    report = audit(path)
    assert report["counts"]["accepted_facts"] == 3
    assert report["counts"]["rejected_rows"] == 1
    assert {row["code"] for row in report["anomalies"]} >= {"missing_marker", "order_mismatch"}
    assert {"code": "missing_marker", "run_id": "run", "cycle_id": 3, "ordinal": 1} in report[
        "anomalies"
    ]
    assert {"code": "order_mismatch", "run_id": "run", "cycle_id": 3, "ordinal": 1} in report[
        "anomalies"
    ]


def test_gap_decision_table(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)), second=1)
    write(path, 3, (item(3, 1, 3),), second=3)
    assert {gap["reason"] for gap in audit(path)["gaps"]} == {"unexplained"}
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)", ("stream", at(1), at(1)))
        db.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("epoch", at(1), at(3), at(3), 2, 1, None),
        )
    report = audit(path)
    assert {(gap["code"], gap["reason"]) for gap in report["gaps"]} == {
        ("ordinal_gap", "stream_queue_loss_overlap"),
        ("cycle_id_gap", "global_queue_loss_overlap"),
    }
    assert {
        "code": "cycle_id_gap",
        "first_missing": 2,
        "last_missing": 2,
        "reason": "global_queue_loss_overlap",
        "epoch_id": "epoch",
    } in report["gaps"]
    assert {
        "code": "ordinal_gap",
        "run_id": "run",
        "cycle_id": 1,
        "first_missing": 2,
        "last_missing": 2,
        "reason": "stream_queue_loss_overlap",
        "stream_ref": "stream",
    } in report["gaps"]
    leading_path = tmp_path / "leading.db"
    database(leading_path)
    write(leading_path, 1, (item(1, 3, 1),), second=1)
    assert audit(leading_path)["gaps"][0]["reason"] == "unexplained"
    with sqlite3.connect(leading_path) as db:
        db.execute("INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)", ("stream", at(1), at(1)))
    assert audit(leading_path)["gaps"][0]["reason"] == "stream_queue_loss_overlap"
    rejected_path = tmp_path / "rejected.db"
    database(rejected_path)
    write(rejected_path, 1, (item(1, 1, 1), item(1, 3, 1)), second=1)
    pending = item(1, 2, 1)
    envelope = json.loads(pending.encoded)
    envelope["fact"]["how"]["source"]["kind"] = "test"
    with sqlite3.connect(rejected_path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 2, "state", canonical_json_bytes(envelope)),
        )
    assert audit(rejected_path)["gaps"] == []


def test_rejected_ordinal_is_present_and_rejected_neighbour_blocks_overlap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 4, 1)), second=1)
    bad = item(1, 2, 1)
    envelope = json.loads(bad.encoded)
    envelope["fact"]["how"]["source"]["kind"] = "test"
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 2, "state", canonical_json_bytes(envelope)),
        )
        db.execute("INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)", ("stream", at(1), at(1)))
    report = audit(path)
    assert report["rejected_rows"] == [
        {"code": "ValueError", "run_id": "run", "cycle_id": 1, "ordinal": 2}
    ]
    assert report["gaps"] == [
        {
            "code": "ordinal_gap",
            "run_id": "run",
            "cycle_id": 1,
            "first_missing": 3,
            "last_missing": 3,
            "reason": "unexplained",
            "stream_ref": None,
        }
    ]


def test_rejected_right_neighbour_blocks_overlap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1),), second=1)
    bad = item(1, 3, 1)
    envelope = json.loads(bad.encoded)
    envelope["fact"]["how"]["source"]["kind"] = "test"
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 3, "state", canonical_json_bytes(envelope)),
        )
        db.execute("INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)", ("stream", at(1), at(1)))
    assert audit(path)["gaps"] == [
        {
            "code": "ordinal_gap",
            "run_id": "run",
            "cycle_id": 1,
            "first_missing": 2,
            "last_missing": 2,
            "reason": "unexplained",
            "stream_ref": None,
        }
    ]


@pytest.mark.parametrize("first_ordinal", [2, 3])
@pytest.mark.parametrize("with_loss", [False, True])
def test_leading_ordinal_gap(tmp_path: Path, first_ordinal: int, with_loss: bool) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, first_ordinal, 1),), second=1)
    if with_loss:
        with sqlite3.connect(path) as db:
            db.execute(
                "INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)",
                ("stream", at(1), at(1)),
            )
    assert audit(path)["gaps"] == [
        {
            "code": "ordinal_gap",
            "run_id": "run",
            "cycle_id": 1,
            "first_missing": 1,
            "last_missing": first_ordinal - 1,
            "reason": "stream_queue_loss_overlap" if with_loss else "unexplained",
            "stream_ref": "stream" if with_loss else None,
        }
    ]


def test_gap_without_marker_uses_right_fact_time(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    raw_fact(path, item(1, 1, 0))
    raw_fact(path, item(1, 3, 0))
    raw_fact(path, item(1, 5, 2))
    report = audit(path, 1, 10)
    assert [(gap["first_missing"], gap["last_missing"]) for gap in report["gaps"]] == [(4, 4)]


def test_rejected_right_without_marker_does_not_hide_later_gap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    raw_fact(path, item(1, 1, 1))
    bad = item(1, 3, 1)
    envelope = json.loads(bad.encoded)
    envelope["fact"]["how"]["source"]["kind"] = "test"
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 1, 3, "state", canonical_json_bytes(envelope)),
        )
    raw_fact(path, item(1, 5, 2))
    report = audit(path)
    assert report["gaps"] == [
        {
            "code": "ordinal_gap",
            "run_id": "run",
            "cycle_id": 1,
            "first_missing": 4,
            "last_missing": 4,
            "reason": "unexplained",
            "stream_ref": None,
        }
    ]


def test_gap_and_anomaly_output_order_is_stable(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(
        path,
        1,
        (item(1, 1, 1), item(1, 3, 1), item(1, 10, 1), item(1, 12, 1)),
        second=1,
    )
    write(path, 3)
    report = audit(path)
    assert [(gap["code"], gap["first_missing"]) for gap in report["gaps"]] == [
        ("cycle_id_gap", 2),
        ("ordinal_gap", 11),
        ("ordinal_gap", 2),
        ("ordinal_gap", 4),
    ]
    assert report["anomalies"] == report["gaps"]


def test_gap_sort_prioritizes_cycle_before_run(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)), run="z", second=1)
    write(path, 2, (item(2, 1, 2), item(2, 3, 2)), run="a", second=2)
    report = audit(path)
    assert [(gap["cycle_id"], gap["run_id"]) for gap in report["gaps"]] == [
        (1, "z"),
        (2, "a"),
    ]
    assert report["anomalies"] == report["gaps"]


def test_raw_cycle_gap_order_with_reused_cycle_id(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)), run="z", second=1)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)), run="a", second=1)
    report = audit(path)
    assert [
        (gap["run_id"], gap["first_missing"], gap["last_missing"]) for gap in report["gaps"]
    ] == [
        ("a", 2, 2),
        ("z", 2, 2),
    ]


@pytest.mark.parametrize(
    ("loss_start", "loss_end", "explained"),
    [(1, 3, True), (3, 3, True), (1, 1, True), (4, 4, False), (0, 0, False)],
)
def test_global_loss_overlap_boundaries(
    tmp_path: Path, loss_start: int, loss_end: int, explained: bool
) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    write(path, 3)
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("epoch", at(loss_start), at(loss_end), at(loss_end), 2, 1, None),
        )
    gap = audit(path)["gaps"][0]
    assert (gap["reason"] == "global_queue_loss_overlap") is explained
    assert gap["epoch_id"] == ("epoch" if explained else None)


def test_reused_cycle_id_across_runs_is_anomaly(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, run="a")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)", ("b", 1, at(1)))
    assert {"code": "non_increasing_cycle_id", "run_id": "b", "cycle_id": 1} in audit(path)[
        "anomalies"
    ]


def test_chain_link_table_and_operation_bytes(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    dec = item(
        1,
        1,
        0,
        fact_type="reaction.decision." + digest,
        value=decision_value(),
        src=source(source_id="layer5.reaction_decision"),
    )
    target = item(
        2,
        1,
        2,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=target_value(),
        src=source("reaction", "layer5.target_evidence"),
    )
    write(path, 1, (dec,), second=0)
    write(path, 2, (target,), second=2)
    report = audit(path, 2, 5)
    assert report["chains"] == [
        {
            "apply_step_id": "step",
            "decision_link": "matched",
            "phases": ["decision"],
            "complete_observation": False,
            "physical_confirmation": False,
            "service_completed_is_execution_only": True,
            "decision_kind": "dispatched",
        }
    ]
    assert report["claim_status"] == {"actuator.target_lifecycle": "core_reserved_checked"}
    assert not report["anomalies"]
    with sqlite3.connect(path) as db:
        row = db.execute(
            "SELECT fact_bytes FROM cycle_event_operations_v1 WHERE fact_type='actuator.target_lifecycle'"
        ).fetchone()
        assert row == (house_fact_canonical_bytes(target.fact),)
        db.execute(
            "UPDATE cycle_event_operations_v1 SET run_id='foreign' WHERE fact_type='actuator.target_lifecycle'"
        )
    assert "foreign_cycle_operation" in {r["code"] for r in audit(path)["anomalies"]}
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM cycle_facts_v1 WHERE cycle_id=1")
    assert audit(path, 2, 5)["chains"][0]["decision_link"] == "link_not_provable"


def test_pruning_is_anomaly(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO stream_early_pruning_v1 VALUES (?, ?)", ("stream", at(1)))
    assert "unexpected_pruning" in {row["code"] for row in audit(path)["anomalies"]}


@given(st.integers(min_value=1, max_value=20))
def test_property_rejected_rows_do_not_enter_counts(count: int) -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "copy.db"
        database(path)
        write(path, 1)
        with sqlite3.connect(path) as db:
            for ordinal in range(1, count + 1):
                pending = item(1, ordinal, 1)
                envelope = json.loads(pending.encoded)
                envelope["fact"]["how"]["source"]["kind"] = "legacy"
                db.execute(
                    "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
                    ("run", 1, ordinal, "state", canonical_json_bytes(envelope)),
                )
        result = audit(path)
        assert result["counts"]["accepted_facts"] == 0
        assert result["counts"]["rejected_rows"] == count


@pytest.mark.parametrize(
    "mutate,code",
    [
        ("missing", "missing_operation"),
        ("bytes", "operation_bytes_mismatch"),
        ("hash", "target_event_id"),
    ],
)
def test_target_operation_and_hash_anomalies(tmp_path: Path, mutate: str, code: str) -> None:
    path = tmp_path / "copy.db"
    database(path)
    pending = item(
        1,
        1,
        1,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=target_value(),
        src=source("reaction", "layer5.target_evidence"),
    )
    write(path, 1, (pending,))
    with sqlite3.connect(path) as db:
        if mutate == "missing":
            db.execute("DELETE FROM cycle_event_operations_v1")
        elif mutate == "bytes":
            db.execute("UPDATE cycle_event_operations_v1 SET fact_bytes=?", (b"{}",))
        else:
            envelope = json.loads(pending.encoded)
            envelope["fact"]["value"]["event_id"] = "0" * 64
            db.execute("UPDATE cycle_facts_v1 SET fact_bytes=?", (canonical_json_bytes(envelope),))
    report = audit(path)
    assert code in {row["code"] for row in report["anomalies"]}


def test_closed_before_complete_and_duplicate_phase(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, "decision"), (2, "closed"), (3, "complete_observation")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(phase=phase),
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    assert {"code": "complete_after_closed", "apply_step_id": "step"} in audit(path)["anomalies"]
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT fact_bytes FROM cycle_facts_v1 WHERE cycle_id=1").fetchone()
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)", ("run", 1, 2, "event", row[0])
        )
    assert {"code": "duplicate_phase", "apply_step_id": "step"} in audit(path)["anomalies"]


def test_complete_before_closed_is_coherent(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, "decision"), (2, "complete_observation"), (3, "closed")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(phase=phase),
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    result = audit(path)
    assert result["anomalies"] == []
    assert result["chains"][0]["complete_observation"] is True


def test_ordinal_gap_remains_unexplained_next_to_operation(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    target = item(
        1,
        1,
        1,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=target_value(),
        src=source("reaction", "layer5.target_evidence"),
    )
    write(path, 1, (target, item(1, 3, 1)))
    assert audit(path)["gaps"][0]["reason"] == "unexplained"


def test_invalid_input_and_missing_schema(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.db"
    args = ["--db", str(missing), "--from", at(0), "--to", at(1)]
    assert v3_audit_offline.main(args) == 2
    assert capsys.readouterr().out == ""
    with sqlite3.connect(missing):
        pass
    assert v3_audit_offline.main(args) == 2
    assert "missing_schema" in capsys.readouterr().err
    assert v3_audit_offline.main(["--db", str(missing), "--from", at(1), "--to", at(0)]) == 2


def test_continuity_window_crosses_prior_boundary(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO continuity_watermark_v1 VALUES (?, ?)", (1, at(20)))
        db.execute(
            "INSERT INTO clock_gap_boundaries_v1 VALUES (?, ?, ?, ?)", ("gap", "opening", at(1), 1)
        )
        db.execute(
            "INSERT INTO clock_gap_boundaries_v1 VALUES (?, ?, ?, ?)", ("gap", "closing", at(9), 0)
        )
        db.execute(
            "INSERT INTO process_interruptions_v1 VALUES (?, ?, ?, ?, ?)",
            (1, at(1), at(9), 9, None),
        )
        db.execute(
            "INSERT INTO source_age_gap_boundaries_v1 VALUES (?, ?, ?, ?)",
            ("stream", "age", "opening", at(1)),
        )
    continuity = audit(path, 3, 7)["continuity_evidence"]
    assert set(continuity["reason_names"]) == {
        "clock_discontinuity",
        "process_interruption",
        "required_stream_unavailable",
        "continuity_metadata_unknown",
    }
    assert continuity["observed_gaps"]["clock_discontinuity"][0]["opening"] == at(1)


@given(st.integers(min_value=0, max_value=6))
def test_property_deterministic_report(count: int) -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "copy.db"
        database(path)
        write(path, 1, tuple(item(1, index + 1, 1) for index in range(count)))
        first = audit(path)
        second = audit(path)
        assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


@pytest.mark.parametrize(
    "left,right,marker,explained",
    [
        (1, 1, 1, True),
        (0, 1, 1, False),
        (1, 2, 1, False),
        (1, 1, 0, False),
    ],
)
def test_ordinal_overlap_mcdc(
    tmp_path: Path, left: int, right: int, marker: int, explained: bool
) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, left), item(1, 3, right)), second=marker)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)", ("stream", at(1), at(1)))
    assert (audit(path)["gaps"][0]["reason"] == "stream_queue_loss_overlap") is explained


@pytest.mark.parametrize(
    "field",
    ["reaction_id", "configuration_generation_id", "reaction_activation_id", "correlation_id"],
)
def test_chain_link_mcdc(tmp_path: Path, field: str) -> None:
    path = tmp_path / "copy.db"
    database(path)
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    dec = item(
        1,
        1,
        1,
        fact_type="reaction.decision." + digest,
        value=decision_value(),
        src=source(source_id="layer5.reaction_decision"),
    )
    value = target_value()
    target_source = source(
        "reaction", "layer5.target_evidence", "different" if field == "correlation_id" else "cycle"
    )
    if field != "correlation_id":
        value[field] = "different"
    target = item(
        2, 1, 2, kind="event", fact_type="actuator.target_lifecycle", value=value, src=target_source
    )
    write(path, 1, (dec,))
    write(path, 2, (target,))
    assert audit(path)["chains"][0]["decision_link"] == "link_not_provable"


@pytest.mark.parametrize(
    "change",
    [
        {"admission": "invalid"},
        {"execution_mode": "invalid"},
        {"outcome": "invalid"},
        {"evaluation_reason_codes": ["invalid"]},
        {"suppression_reason_codes": ["invalid"]},
        {"admission_suppression_codes": ["invalid"]},
        {"reaction_activation_id": 1},
        {"reaction_id": ""},
    ],
)
def test_rejects_invalid_decision_value(tmp_path: Path, change: dict[str, object]) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    value = decision_value()
    value.update(change)
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    pending = item(
        1,
        1,
        1,
        fact_type="reaction.decision." + digest,
        value=value,
        src=source(source_id="layer5.reaction_decision"),
    )
    raw_fact(path, pending)
    result = audit(path)
    assert result["counts"]["accepted_facts"] == 0
    assert result["counts"]["rejected_rows"] == 1
    assert result["rejected_rows"][0]["code"] == "decision_shape"


@pytest.mark.parametrize("admission", ["admitted", "blocked", "not_reached"])
def test_decision_admission_vocabulary(admission: str) -> None:
    value = decision_value()
    value["admission"] = admission
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    v3_audit_offline._typed_value("reaction.decision." + digest, value, True)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("evaluation_reason_codes", [1]),
        ("suppression_reason_codes", [1]),
        ("failed_guard_capabilities", [1]),
        ("admission_suppression_codes", [1]),
    ],
)
def test_decision_rejects_non_string_codes(field: str, value: object) -> None:
    decision = decision_value()
    decision[field] = value
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    with pytest.raises(ValueError, match="decision_shape"):
        v3_audit_offline._typed_value("reaction.decision." + digest, decision, True)


def test_decision_rejects_non_mapping_value() -> None:
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    for value in ([], list(v3_audit_offline.DECISION_FIELDS)):
        with pytest.raises(ValueError, match="decision_shape"):
            v3_audit_offline._typed_value("reaction.decision." + digest, value, True)


@pytest.mark.parametrize(
    ("value", "available"),
    [([], True), (list(v3_audit_offline.TARGET_FIELDS), True), (target_value(), False)],
)
def test_target_rejects_shape_or_unavailability(value: object, available: bool) -> None:
    with pytest.raises(ValueError, match="target_shape"):
        v3_audit_offline._typed_value("actuator.target_lifecycle", value, available)


def test_target_rejects_truthy_non_string_id() -> None:
    value = target_value()
    value["actuator_id"] = 1
    with pytest.raises(ValueError, match="target_shape"):
        v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


def test_target_rejects_non_sequence_facets_in_closed_phase() -> None:
    value = target_value(phase="closed")
    value["targeted_facets"] = ""
    with pytest.raises(ValueError, match="target_shape"):
        v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


def test_target_rejects_extra_expected_facet() -> None:
    value = target_value()
    value["expected_facets"] = {"power": "true", "extra": "value"}
    with pytest.raises(ValueError, match="target_phase_fields"):
        v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


@pytest.mark.parametrize("reason", ["superseded_apply", "authority_revoked"])
def test_target_accepts_closed_reason_vocabulary(reason: str) -> None:
    value = target_value(phase="closed")
    value["close_reason"] = reason
    v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


@pytest.mark.parametrize(
    "change",
    [
        {"phase": "invalid"},
        {"target_contract_id": None},
        {"matcher_id": None},
        {"decision_kind": None},
        {"targeted_facets": []},
        {"expected_facets": {"power": "unknown"}},
        {"expected_facets": {"power": "on"}},
        {"expected_facets": {"power": "off"}},
        {"linked_edge_id": "edge"},
        {"close_reason": "observation_break"},
    ],
)
def test_rejects_invalid_target_value(tmp_path: Path, change: dict[str, object]) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    value = target_value()
    value.update(change)
    if change.get("phase") == "invalid":
        value["event_id"] = sha256(canonical_json_bytes(["step", "invalid"])).hexdigest()
    pending = item(
        1,
        1,
        1,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=value,
        src=source("reaction", "layer5.target_evidence"),
    )
    raw_fact(path, pending)
    result = audit(path)
    assert result["counts"]["accepted_facts"] == 0
    assert result["counts"]["rejected_rows"] == 1
    assert result["rejected_rows"][0]["code"] == (
        "target_phase" if change.get("phase") == "invalid" else "target_phase_fields"
    )
    assert {
        "code": "target_phase" if change.get("phase") == "invalid" else "target_phase_fields",
        "run_id": "run",
        "cycle_id": 1,
        "ordinal": 1,
    } in result["anomalies"]


@pytest.mark.parametrize("power", ["true", "false"])
def test_target_decision_power_vocabulary(power: str) -> None:
    value = target_value()
    value["expected_facets"] = {"power": power}
    v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


@pytest.mark.parametrize(
    ("phase", "change"),
    [
        ("complete_observation", {"target_contract_id": "light_state_target_v1"}),
        ("complete_observation", {"matcher_id": "light_state_v1.power.eq.v1"}),
        ("complete_observation", {"decision_kind": "dispatched"}),
        ("complete_observation", {"targeted_facets": ["power"]}),
        ("complete_observation", {"expected_facets": {"power": "true"}}),
        ("complete_observation", {"close_reason": "observation_break"}),
        ("closed", {"close_reason": None}),
        ("closed", {"linked_edge_id": "edge"}),
    ],
)
def test_target_non_decision_phase_fields(phase: str, change: dict[str, object]) -> None:
    value = target_value(phase=phase)
    value.update(change)
    with pytest.raises(ValueError, match="target_phase_fields"):
        v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


@pytest.mark.parametrize("phase", ["complete_observation", "closed"])
def test_target_non_decision_phase_valid(phase: str) -> None:
    value = target_value(phase=phase)
    if phase == "complete_observation":
        value["linked_edge_id"] = "edge"
    v3_audit_offline._typed_value("actuator.target_lifecycle", value, True)


def test_complete_observation_requires_coherent_operation(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, "decision"), (2, "complete_observation")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(phase=phase),
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    result = audit(path)
    assert result["chains"][0]["physical_confirmation"] is True
    with sqlite3.connect(path) as db:
        db.execute("UPDATE cycle_event_operations_v1 SET fact_bytes=? WHERE cycle_id=2", (b"{}",))
    result = audit(path)
    assert result["chains"][0]["physical_confirmation"] is False
    assert "operation_bytes_mismatch" in {row["code"] for row in result["anomalies"]}


@pytest.mark.parametrize(
    ("mutation", "finding"),
    [
        ("missing", "missing_operation"),
        ("foreign", "foreign_cycle_operation"),
        ("bytes", "operation_bytes_mismatch"),
    ],
)
def test_decision_operation_required_for_complete_chain(
    tmp_path: Path, mutation: str, finding: str
) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, "decision"), (2, "complete_observation")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(phase=phase),
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    with sqlite3.connect(path) as db:
        if mutation == "missing":
            db.execute("DELETE FROM cycle_event_operations_v1 WHERE cycle_id=1")
        elif mutation == "foreign":
            db.execute("UPDATE cycle_event_operations_v1 SET run_id='other' WHERE cycle_id=1")
        else:
            db.execute(
                "UPDATE cycle_event_operations_v1 SET fact_bytes=? WHERE cycle_id=1", (b"{}",)
            )
    result = audit(path)
    assert result["chains"][0]["physical_confirmation"] is False
    assert {"code": finding, "run_id": "run", "cycle_id": 1, "ordinal": 1} in result["anomalies"]


def test_missing_decision_phase_and_orphan_operation(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    pending = item(
        1,
        1,
        1,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=target_value(phase="complete_observation"),
        src=source("reaction", "layer5.target_evidence"),
    )
    write(path, 1, (pending,))
    assert {"code": "phase_without_decision", "apply_step_id": "step"} in audit(path)["anomalies"]
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM cycle_facts_v1")
    assert {
        "code": "orphan_operation",
        "fact_type": "actuator.target_lifecycle",
        "event_id": target_value(phase="complete_observation")["event_id"],
        "run_id": "run",
        "cycle_id": 1,
    } in audit(path)["anomalies"]


def test_report_contract_omits_payloads(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1, value={"private": "sentinel-private-value"}),))
    report = audit(path)
    assert set(report) == {
        "schema_version",
        "interval",
        "database_integrity",
        "validation_scope",
        "claim_status",
        "counts",
        "provenance",
        "continuity_evidence",
        "retention_coverage",
        "gaps",
        "chains",
        "rejected_rows",
        "anomalies",
        "limits",
    }
    assert report["claim_status"] == {"signal": "unverified_staged_claim"}
    assert (
        report["provenance"]["note"]
        == "Correlation IDs are causal context, not authorization proof."
    )
    assert "sentinel-private-value" not in json.dumps(report)


def test_invalid_utf8_fact_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    with sqlite3.connect(path) as db:
        db.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)", ("run", 1, 1, "state", b"\xff")
        )
    result = audit(path)
    assert result["counts"]["accepted_facts"] == 0
    assert result["rejected_rows"][0]["code"] == "UnicodeDecodeError"


def test_decoded_order_regression_and_when_regression(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 2),))
    raw_fact(path, item(1, 1, 1), ordinal=2)
    codes = {row["code"] for row in audit(path)["anomalies"]}
    assert {"order_mismatch", "non_increasing_ordinal", "regressing_when"} <= codes
    assert {"code": "regressing_when", "run_id": "run", "cycle_id": 1, "ordinal": 2} in audit(path)[
        "anomalies"
    ]
    assert {
        "code": "non_increasing_ordinal",
        "run_id": "run",
        "cycle_id": 1,
        "ordinal": 2,
    } in audit(path)["anomalies"]


def test_core_claim_kind_and_source_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    digest = sha256(canonical_json_bytes(["r"])).hexdigest()
    bad = item(
        1,
        1,
        1,
        kind="event",
        fact_type="reaction.decision." + digest,
        value=decision_value(),
        src=source(source_id="wrong"),
    )
    raw_fact(path, bad)
    result = audit(path)
    assert "core_claim_mismatch" in {row["code"] for row in result["anomalies"]}
    assert {"code": "core_claim_mismatch", "run_id": "run", "cycle_id": 1, "ordinal": 1} in result[
        "anomalies"
    ]
    assert result["claim_status"] == {"reaction.decision." + digest: "core_reserved_checked"}


@pytest.mark.parametrize("fact_type", ["decision", "target"])
def test_core_claim_rejects_wrong_source_with_correct_kind(tmp_path: Path, fact_type: str) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1)
    if fact_type == "decision":
        digest = sha256(canonical_json_bytes(["r"])).hexdigest()
        pending = item(
            1,
            1,
            1,
            fact_type="reaction.decision." + digest,
            value=decision_value(),
            src=source(source_id="wrong"),
        )
    else:
        pending = item(
            1,
            1,
            1,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(),
            src=source("reaction", "wrong"),
        )
    raw_fact(path, pending)
    assert {"code": "core_claim_mismatch", "run_id": "run", "cycle_id": 1, "ordinal": 1} in audit(
        path
    )["anomalies"]


def test_target_core_claim_mismatch_blocks_physical_confirmation(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, "decision"), (2, "complete_observation")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(phase=phase),
            src=source("reaction", "wrong" if phase == "decision" else "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    report = audit(path)
    assert {"code": "core_claim_mismatch", "run_id": "run", "cycle_id": 1, "ordinal": 1} in report[
        "anomalies"
    ]
    assert report["chains"][0]["physical_confirmation"] is False


def test_interval_skips_earlier_gap_but_reports_later_gap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)))
    write(path, 3, (item(3, 1, 3), item(3, 3, 3)))
    report = audit(path, 2, 5)
    assert [gap["cycle_id"] for gap in report["gaps"] if gap["code"] == "ordinal_gap"] == [3]


def test_interval_skips_earlier_cycle_gap_but_reports_later_gap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle in (1, 3, 5):
        write(path, cycle)
    assert [gap["first_missing"] for gap in audit(path, 4, 6)["gaps"]] == [4]


def test_interval_skips_earlier_chain_but_reports_later_chain(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, step in ((1, "early"), (3, "later")):
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=target_value(step=step),
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    assert [row["apply_step_id"] for row in audit(path, 2, 5)["chains"]] == ["later"]


def test_known_watermark_never_certifies_full_history(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO continuity_watermark_v1 VALUES (?, ?)", (1, at(20)))
    continuity = audit(path, 0, 10)["continuity_evidence"]
    assert continuity["reason_names"] == []
    assert continuity["status"] == "incomplete_or_uncertain"


@pytest.mark.parametrize(
    "first,second,change,expected",
    [
        ("complete_observation", "decision", None, "phase_before_decision"),
        ("decision", "complete_observation", "actuator_id", "phase_identity_mismatch"),
    ],
)
def test_phase_order_and_identity(
    tmp_path: Path, first: str, second: str, change: str | None, expected: str
) -> None:
    path = tmp_path / "copy.db"
    database(path)
    for cycle, phase in ((1, first), (2, second)):
        value = target_value(phase=phase)
        if change and cycle == 2:
            value[change] = "other"
        pending = item(
            cycle,
            1,
            cycle,
            kind="event",
            fact_type="actuator.target_lifecycle",
            value=value,
            src=source("reaction", "layer5.target_evidence"),
        )
        write(path, cycle, (pending,))
    result = audit(path)
    assert {"code": expected, "apply_step_id": "step"} in result["anomalies"]
    assert result["chains"][0]["physical_confirmation"] is False


def test_already_satisfied_decision_is_not_service_or_physical_confirmation(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    value = target_value()
    value["decision_kind"] = "already_satisfied"
    pending = item(
        1,
        1,
        1,
        kind="event",
        fact_type="actuator.target_lifecycle",
        value=value,
        src=source("reaction", "layer5.target_evidence"),
    )
    write(path, 1, (pending,))
    chain = audit(path)["chains"][0]
    assert chain["decision_kind"] == "already_satisfied"
    assert chain["physical_confirmation"] is False
    assert chain["service_completed_is_execution_only"] is True


def test_old_unpaired_closing_does_not_claim_window_gap(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO continuity_watermark_v1 VALUES (?, ?)", (1, at(20)))
        db.execute(
            "INSERT INTO clock_gap_boundaries_v1 VALUES (?, ?, ?, ?)", ("old", "closing", at(1), 0)
        )
    continuity = audit(path, 3, 7)["continuity_evidence"]
    assert continuity["observed_gaps"]["clock_discontinuity"] == []


def test_timeline_gaps_follow_requested_interval(tmp_path: Path) -> None:
    path = tmp_path / "copy.db"
    database(path)
    write(path, 1, (item(1, 1, 1), item(1, 3, 1)), second=1)
    write(path, 3, (item(3, 1, 3),), second=3)
    assert len(audit(path, 0, 2)["gaps"]) == 2
    assert audit(path, 4, 6)["gaps"] == []
