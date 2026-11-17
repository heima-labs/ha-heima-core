"""Read-only audit of a coherent copy of the V3 fact database."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.fact_types import fact_type_matches
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import house_fact_canonical_bytes
from custom_components.heima.v3.contracts.instants import validate_instant
from custom_components.heima.v3.storage.queued_fact_codec import decode_queued_fact

SCHEMA_VERSION = 1
TABLES = (
    "cycle_commit_markers_v1",
    "cycle_facts_v1",
    "cycle_event_operations_v1",
    "continuity_watermark_v1",
    "process_interruptions_v1",
    "process_interruption_closures_v1",
    "orderly_observation_stops_v1",
    "clock_gap_boundaries_v1",
    "stream_queue_losses_v1",
    "global_queue_loss_epochs_v1",
    "global_queue_loss_closures_v1",
    "source_age_gap_boundaries_v1",
    "source_age_gap_pruning_floor_v1",
    "loss_stream_bindings_v1",
    "stream_early_pruning_v1",
    "fact_type_time_pruning_v1",
)
DECISION_FIELDS = {
    "reaction_id",
    "reaction_descriptor_id",
    "configuration_generation_id",
    "reaction_activation_id",
    "execution_mode",
    "outcome",
    "evaluation_reason_codes",
    "suppression_reason_codes",
    "failed_guard_capabilities",
    "admission",
    "admission_suppression_codes",
}
TARGET_FIELDS = {
    "event_id",
    "phase",
    "apply_step_id",
    "reaction_id",
    "configuration_generation_id",
    "reaction_activation_id",
    "actuator_id",
    "controlled_channel",
    "target_contract_id",
    "targeted_facets",
    "expected_facets",
    "matcher_id",
    "decision_kind",
    "linked_edge_id",
    "close_reason",
}
EXECUTION_MODES = {
    "configuration_invalid",
    "notification_only",
    "authorized_awaiting_household_consent",
    "automatic",
}
DECISION_OUTCOMES = {"not_triggered", "guards_unsatisfied", "abstained", "eligible", "normal_exit"}
EVALUATION_CODES = {
    "trigger_not_matched",
    "semantic_guard_unsatisfied",
    "occupied_without_residents_pause",
    "absence_below_minimum",
    "recovery_beyond_horizon",
}
SUPPRESSION_CODES = {
    "outside_operating_envelope",
    "artifact_stale",
    "missing_required_input",
    "stale_required_input",
    "artifact_incompatible",
    "manual_hold_active",
    "command_ownership_unavailable",
    "actuator_capability_unavailable",
    "actuator_state_unconfirmed",
    "active_channel_unmanaged_after_restart",
    "cooldown_active",
    "action_guard_active",
}


def _identity(_fact_type: str, value: object) -> object:
    return value


def _within(when: str, interval: HistoryInterval) -> bool:
    return interval.start <= when < interval.end


def _overlap(start: str, end: str, interval: HistoryInterval) -> bool:
    return start < interval.end and end >= interval.start


def _rows(db: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    cursor = db.execute(f"SELECT * FROM {table}")
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor]


def _finding(code: str, **key: object) -> dict[str, object]:
    return {"code": code, **key}


def _typed_value(fact_type: str, value: object, available: bool) -> None:
    if fact_type_matches("reaction.decision.*", fact_type):
        if not available:
            if value is not None:
                raise ValueError("unavailable_decision_value")
            return
        if not isinstance(value, Mapping) or set(value) != DECISION_FIELDS:
            raise ValueError("decision_shape")
        if not all(
            isinstance(value[name], str) and value[name]
            for name in (
                "reaction_id",
                "reaction_descriptor_id",
                "configuration_generation_id",
                "execution_mode",
                "outcome",
                "admission",
            )
        ):
            raise ValueError("decision_shape")
        if value["reaction_activation_id"] is not None and not isinstance(
            value["reaction_activation_id"], str
        ):
            raise ValueError("decision_shape")
        if any(
            not isinstance(value[name], (tuple, list))
            or any(not isinstance(item, str) for item in value[name])
            for name in (
                "evaluation_reason_codes",
                "suppression_reason_codes",
                "failed_guard_capabilities",
                "admission_suppression_codes",
            )
        ):
            raise ValueError("decision_shape")
        if (
            value["execution_mode"] not in EXECUTION_MODES
            or value["outcome"] not in DECISION_OUTCOMES
            or value["admission"] not in ("admitted", "blocked", "not_reached")
            or any(code not in EVALUATION_CODES for code in value["evaluation_reason_codes"])
            or any(
                code not in SUPPRESSION_CODES
                for name in ("suppression_reason_codes", "admission_suppression_codes")
                for code in value[name]
            )
        ):
            raise ValueError("decision_shape")
        digest = sha256(canonical_json_bytes([value["reaction_id"]])).hexdigest()
        if fact_type != "reaction.decision." + digest:
            raise ValueError("decision_fact_type")
    elif fact_type == "actuator.target_lifecycle":
        if not available or not isinstance(value, Mapping) or set(value) != TARGET_FIELDS:
            raise ValueError("target_shape")
        phase = value["phase"]
        if phase not in ("decision", "complete_observation", "closed"):
            raise ValueError("target_phase")
        if any(
            not isinstance(value[name], str) or not value[name]
            for name in (
                "event_id",
                "apply_step_id",
                "actuator_id",
                "controlled_channel",
            )
        ):
            raise ValueError("target_shape")
        if not isinstance(value["targeted_facets"], (tuple, list)) or not isinstance(
            value["expected_facets"], Mapping
        ):
            raise ValueError("target_shape")
        if any(
            item is not None and not isinstance(item, str)
            for item in (
                value["reaction_id"],
                value["configuration_generation_id"],
                value["reaction_activation_id"],
                value["linked_edge_id"],
            )
        ):
            raise ValueError("target_shape")
        expected = sha256(canonical_json_bytes([value["apply_step_id"], phase])).hexdigest()
        if value["event_id"] != expected:
            raise ValueError("target_event_id")
        if phase == "decision":
            if (
                value["target_contract_id"] != "light_state_target_v1"
                or value["matcher_id"] != "light_state_v1.power.eq.v1"
                or value["decision_kind"] not in ("already_satisfied", "dispatched")
                or tuple(value["targeted_facets"]) != ("power",)
                or not isinstance(value["expected_facets"], Mapping)
                or set(value["expected_facets"]) != {"power"}
                or value["expected_facets"]["power"] not in ("true", "false")
                or value["linked_edge_id"] is not None
                or value["close_reason"] is not None
            ):
                raise ValueError("target_phase_fields")
        elif (
            value["target_contract_id"] is not None
            or value["matcher_id"] is not None
            or value["decision_kind"] is not None
            or tuple(value["targeted_facets"]) != ()
            or value["expected_facets"] != {}
        ):
            raise ValueError("target_phase_fields")
        if phase == "closed" and value["close_reason"] not in (
            "superseded_apply",
            "authority_revoked",
            "observation_break",
        ):
            raise ValueError("target_phase_fields")
        if phase != "closed" and value["close_reason"] is not None:
            raise ValueError("target_phase_fields")
        if phase != "complete_observation" and value["linked_edge_id"] is not None:
            raise ValueError("target_phase_fields")


def _metadata(
    db: sqlite3.Connection, interval: HistoryInterval
) -> tuple[dict[str, object], dict[str, list[dict[str, Any]]], list[dict[str, object]]]:
    raw = {table: _rows(db, table) for table in TABLES[3:]}
    anomalies: list[dict[str, object]] = []
    for table in ("stream_early_pruning_v1", "fact_type_time_pruning_v1"):
        for row in raw[table]:
            anomalies.append(
                _finding(
                    "unexpected_pruning",
                    table=table,
                    key=row.get("stream_ref", row.get("fact_type")),
                )
            )
    bindings = {
        row["stream_ref"]: {"kind": row["kind"], "fact_type": row["fact_type"]}
        for row in raw["loss_stream_bindings_v1"]
    }

    def selected(table: str, time_columns: tuple[str, ...]) -> list[dict[str, object]]:
        result = []
        for row in raw[table]:
            times = [row[column] for column in time_columns if row.get(column) is not None]
            if times and min(times) < interval.end and max(times) >= interval.start:
                safe = {
                    key: val
                    for key, val in row.items()
                    if key
                    not in (
                        "where_key",
                        "generation_id",
                        "availability_fingerprint",
                        "accounting_run_id",
                        "run_id",
                    )
                }
                if "stream_ref" in row:
                    safe["stream"] = bindings.get(row["stream_ref"], {"status": "binding_unknown"})
                result.append(safe)
        return sorted(result, key=lambda item: json.dumps(item, sort_keys=True))

    def boundaries(table: str, identity: tuple[str, ...]) -> list[dict[str, object]]:
        grouped: dict[tuple[object, ...], dict[str, dict[str, Any]]] = defaultdict(dict)
        for row in raw[table]:
            grouped[tuple(row[name] for name in identity)][row["boundary"]] = row
        result: list[dict[str, object]] = []
        for key, pair in grouped.items():
            opening = pair.get("opening")
            closing = pair.get("closing")
            start = opening["when_utc"] if opening else None
            end = closing["when_utc"] if closing else None
            if (start is None and (end is None or end >= interval.start)) or (
                start is not None
                and start < interval.end
                and (end is None or end >= interval.start)
            ):
                record = {**dict(zip(identity, key, strict=True)), "opening": start, "closing": end}
                if "stream_ref" in record:
                    record["stream"] = bindings.get(
                        record["stream_ref"], {"status": "binding_unknown"}
                    )
                result.append(record)
        return sorted(result, key=lambda row: json.dumps(row, sort_keys=True))

    interruption_rows = [
        {key: value for key, value in row.items() if key != "open_slot"}
        for row in raw["process_interruptions_v1"]
        if row["start_at"] is None
        or (
            row["start_at"] < interval.end
            and (row["closed_at"] is None or row["closed_at"] >= interval.start)
        )
    ]
    interruption_rows.sort(key=lambda row: row["interruption_id"])
    global_closures = {row["epoch_id"]: row for row in raw["global_queue_loss_closures_v1"]}
    global_gaps = [
        {key: value for key, value in row.items() if key != "open_slot"}
        for row in raw["global_queue_loss_epochs_v1"]
        if row["first_lost_at"] < interval.end
        and (
            row["epoch_id"] not in global_closures
            or global_closures[row["epoch_id"]]["intake_at"] >= interval.start
        )
    ]
    global_gaps.sort(key=lambda row: row["epoch_id"])
    gaps = {
        "process_interruption": interruption_rows,
        "clock_discontinuity": boundaries("clock_gap_boundaries_v1", ("gap_id",)),
        "queue_overflow": selected("stream_queue_losses_v1", ("first_lost_at", "last_lost_at"))
        + global_gaps,
        "required_stream_unavailable": boundaries(
            "source_age_gap_boundaries_v1", ("stream_ref", "gap_id")
        ),
    }
    retention = {
        "stream_early_pruning": selected("stream_early_pruning_v1", ("last_early_pruning_at",)),
        "fact_type_time_pruning": selected("fact_type_time_pruning_v1", ("last_cutoff",)),
        "source_age_gap_pruning_floor": selected(
            "source_age_gap_pruning_floor_v1", ("pruned_through",)
        ),
    }
    watermark = raw["continuity_watermark_v1"]
    unknown = (
        not watermark
        or watermark[0]["observed_at"] < interval.end
        or any(
            row["opening"] is None
            for row in gaps["clock_discontinuity"] + gaps["required_stream_unavailable"]
        )
        or any(
            row["stream_ref"] not in bindings
            for table in ("stream_queue_losses_v1", "source_age_gap_boundaries_v1")
            for row in raw[table]
        )
    )
    continuity: dict[str, object] = {
        "status": "incomplete_or_uncertain",
        "durable_watermark": watermark[0]["observed_at"] if watermark else None,
        "reason_names": sorted(
            [
                *(name for name, rows in gaps.items() if rows),
                *(["continuity_metadata_unknown"] if unknown else []),
            ]
        ),
        "observed_gaps": gaps,
        "orderly_observation_stops": selected("orderly_observation_stops_v1", ("stopped_at",)),
        "process_interruption_closures": selected(
            "process_interruption_closures_v1", ("intake_at",)
        ),
        "global_queue_loss_closures": selected("global_queue_loss_closures_v1", ("intake_at",)),
        "stream_bindings": sorted(
            ({"stream_ref": key, **value} for key, value in bindings.items()),
            key=lambda row: row["stream_ref"],
        ),
        "limit": "Durable copy lacks live acknowledgement state and staged binding proofs; full historical completeness cannot be certified.",
    }
    return {"continuity": continuity, "retention_coverage": retention}, raw, anomalies


def audit(db: sqlite3.Connection, interval: HistoryInterval) -> dict[str, object]:
    schema = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = sorted(set(TABLES) - schema)
    if missing:
        raise ValueError("missing_schema:" + ",".join(missing))
    integrity = db.execute("PRAGMA quick_check").fetchone()
    if integrity != ("ok",):
        raise ValueError("database_integrity")
    metadata, raw, anomalies = _metadata(db, interval)
    markers = _rows(db, "cycle_commit_markers_v1")
    marker_by_key = {(r["run_id"], r["cycle_id"]): r for r in markers}
    operations = {
        (r["fact_type"], r["operation_id"]): r
        for r in _rows(db, "cycle_event_operations_v1")
        if r["fact_type"] == "actuator.target_lifecycle"
    }
    matched_operations: set[tuple[str, str]] = set()
    facts = sorted(
        _rows(db, "cycle_facts_v1"), key=lambda r: (r["cycle_id"], r["ordinal"], r["run_id"])
    )
    raw_cycle_keys = {(row["run_id"], row["cycle_id"]) for row in facts}
    rejected: list[dict[str, object]] = []
    accepted: list[dict[str, Any]] = []
    by_cycle: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    all_by_cycle: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    accepted_when: dict[tuple[str, int, int], str] = {}
    for row in facts:
        all_by_cycle[(row["run_id"], row["cycle_id"])].append(row)
        key = {name: row[name] for name in ("run_id", "cycle_id", "ordinal")}
        try:
            decoded = decode_queued_fact(
                row["fact_bytes"], value_decoder=_identity, test_mode=False
            )
            fact = decoded.fact
            _typed_value(fact.fact_type, fact.value, fact.how.available)
        except (ValueError, TypeError, KeyError, OverflowError, UnicodeError) as exc:
            if str(exc).startswith("target_"):
                anomalies.append(_finding(str(exc), **key))
            rejected.append(
                _finding(
                    type(exc).__name__
                    if not str(exc).startswith(("target_", "decision_"))
                    else str(exc),
                    **key,
                )
            )
            continue
        if (row["run_id"], row["cycle_id"]) not in marker_by_key:
            anomalies.append(_finding("missing_marker", **key))
        if (decoded.order.cycle_id, decoded.order.ordinal) != (row["cycle_id"], row["ordinal"]):
            anomalies.append(_finding("order_mismatch", **key))
        if fact_type_matches("reaction.decision.*", fact.fact_type):
            if row["kind"] != "state" or fact.how.source.source_id != "layer5.reaction_decision":
                anomalies.append(_finding("core_claim_mismatch", **key))
        if fact.fact_type == "actuator.target_lifecycle":
            operation_valid = True
            if row["kind"] != "event" or fact.how.source.source_id != "layer5.target_evidence":
                anomalies.append(_finding("core_claim_mismatch", **key))
                operation_valid = False
            op = operations.get((fact.fact_type, cast(dict[str, Any], fact.value)["event_id"]))
            if op is None:
                anomalies.append(_finding("missing_operation", **key))
                operation_valid = False
            else:
                matched_operations.add(
                    (fact.fact_type, cast(str, cast(dict[str, Any], fact.value)["event_id"]))
                )
                if (op["run_id"], op["cycle_id"]) != (row["run_id"], row["cycle_id"]):
                    anomalies.append(_finding("foreign_cycle_operation", **key))
                    operation_valid = False
                if op["fact_bytes"] != house_fact_canonical_bytes(fact):
                    anomalies.append(_finding("operation_bytes_mismatch", **key))
                    operation_valid = False
        record = {
            **row,
            "fact": fact,
            "decoded_order": decoded.order,
            "operation_valid": operation_valid
            if fact.fact_type == "actuator.target_lifecycle"
            else None,
        }
        accepted.append(record)
        by_cycle[(row["run_id"], row["cycle_id"])].append(record)
        accepted_when[(row["run_id"], row["cycle_id"], row["ordinal"])] = fact.when
    for fact_type, operation_id in sorted(operations.keys() - matched_operations):
        operation = operations[(fact_type, operation_id)]
        anomalies.append(
            _finding(
                "orphan_operation",
                fact_type=fact_type,
                event_id=operation_id,
                run_id=operation["run_id"],
                cycle_id=operation["cycle_id"],
            )
        )
    for cycle_key, rows in by_cycle.items():
        previous = None
        for record in rows:
            if previous and record["fact"].when < previous["fact"].when:
                anomalies.append(
                    _finding(
                        "regressing_when",
                        run_id=cycle_key[0],
                        cycle_id=cycle_key[1],
                        ordinal=record["ordinal"],
                    )
                )
            previous = record
    stream_losses = raw["stream_queue_losses_v1"]
    global_losses = raw["global_queue_loss_epochs_v1"]
    gaps: list[dict[str, object]] = []
    for cycle_key, rows in sorted(by_cycle.items(), key=lambda pair: (pair[0][1], pair[0][0])):
        for left, right in zip(rows, rows[1:]):
            if right["decoded_order"].ordinal <= left["decoded_order"].ordinal:
                anomalies.append(
                    _finding(
                        "non_increasing_ordinal",
                        run_id=cycle_key[0],
                        cycle_id=cycle_key[1],
                        ordinal=right["ordinal"],
                    )
                )
    for cycle_key, rows in sorted(all_by_cycle.items(), key=lambda pair: (pair[0][1], pair[0][0])):
        marker = marker_by_key.get(cycle_key)
        for raw_left, raw_right in zip((None, *rows), rows):
            left_ordinal = raw_left["ordinal"] if raw_left else 0
            if raw_right["ordinal"] > left_ordinal + 1:
                right_when = accepted_when.get((*cycle_key, raw_right["ordinal"]))
                left_when = (
                    accepted_when.get((*cycle_key, raw_left["ordinal"])) if raw_left else None
                )
                instant = marker["completed_at"] if marker else right_when
                if instant is None:
                    continue
                if not _within(instant, interval):
                    continue
                overlap = next(
                    (
                        loss
                        for loss in stream_losses
                        if loss["first_lost_at"] <= instant <= loss["last_lost_at"]
                        and (
                            raw_left is None
                            or left_when is not None
                            and loss["first_lost_at"] <= left_when <= loss["last_lost_at"]
                        )
                        and right_when is not None
                        and loss["first_lost_at"] <= right_when <= loss["last_lost_at"]
                    ),
                    None,
                )
                gaps.append(
                    _finding(
                        "ordinal_gap",
                        run_id=cycle_key[0],
                        cycle_id=cycle_key[1],
                        first_missing=left_ordinal + 1,
                        last_missing=raw_right["ordinal"] - 1,
                        reason="stream_queue_loss_overlap" if overlap else "unexplained",
                        stream_ref=overlap["stream_ref"] if overlap else None,
                    )
                )
    ordered_markers = sorted(markers, key=lambda row: (row["cycle_id"], row["run_id"]))
    for left, right in zip(ordered_markers, ordered_markers[1:]):
        if right["cycle_id"] <= left["cycle_id"]:
            anomalies.append(
                _finding(
                    "non_increasing_cycle_id", run_id=right["run_id"], cycle_id=right["cycle_id"]
                )
            )
        elif right["cycle_id"] > left["cycle_id"] + 1:
            if not _overlap(left["completed_at"], right["completed_at"], interval):
                continue
            overlap = next(
                (
                    loss
                    for loss in global_losses
                    if loss["first_lost_at"] <= right["completed_at"]
                    and loss["last_lost_at"] >= left["completed_at"]
                ),
                None,
            )
            gaps.append(
                _finding(
                    "cycle_id_gap",
                    first_missing=left["cycle_id"] + 1,
                    last_missing=right["cycle_id"] - 1,
                    reason="global_queue_loss_overlap" if overlap else "unexplained",
                    epoch_id=overlap["epoch_id"] if overlap else None,
                )
            )
    for gap in gaps:
        if gap["reason"] == "unexplained":
            anomalies.append(gap)
    selected = [row for row in accepted if _within(row["fact"].when, interval)]
    counts = {
        field: dict(
            sorted(
                Counter(
                    (row["fact"].fact_type if field == "fact_type" else row[field])
                    for row in selected
                ).items()
            )
        )
        for field in ("fact_type", "kind", "run_id")
    }
    provenance = {
        field: dict(
            sorted(
                Counter(
                    getattr(row["fact"].how.source, field) or "<none>" for row in selected
                ).items()
            )
        )
        for field in ("kind", "source_id", "configuration_fingerprint", "correlation_id")
    }
    chains, phase_anomalies = _chains(accepted, interval)
    anomalies.extend(phase_anomalies)
    anomalies.sort(key=lambda item: json.dumps(item, sort_keys=True))
    rejected.sort(key=lambda item: (item["cycle_id"], item["ordinal"], item["run_id"]))
    gaps.sort(key=lambda item: json.dumps(item, sort_keys=True))
    return {
        "schema_version": SCHEMA_VERSION,
        "interval": {
            "from": interval.start,
            "to": interval.end,
            "include_start": True,
            "include_end": False,
        },
        "database_integrity": "ok",
        "validation_scope": "Envelope-level for other fact types; typed decision and target values only.",
        "claim_status": {
            fact_type: (
                "core_reserved_checked"
                if fact_type == "actuator.target_lifecycle"
                or fact_type_matches("reaction.decision.*", fact_type)
                else "unverified_staged_claim"
            )
            for fact_type in sorted({row["fact"].fact_type for row in selected})
        },
        "counts": {
            **counts,
            "accepted_facts": len(selected),
            "markers": len(markers),
            "empty_marked_cycles": sum(
                (r["run_id"], r["cycle_id"]) not in raw_cycle_keys for r in markers
            ),
            "rejected_rows": len(rejected),
            "findings": len(anomalies),
        },
        "provenance": {
            **provenance,
            "note": "Correlation IDs are causal context, not authorization proof.",
        },
        "continuity_evidence": metadata["continuity"],
        "retention_coverage": metadata["retention_coverage"],
        "gaps": gaps,
        "chains": chains,
        "rejected_rows": rejected,
        "anomalies": anomalies,
        "limits": [
            "Trailing ordinals cannot be detected because markers store no allocated append count.",
            "A failed cross-cycle re-emission leaves no durable trace and is not visible offline.",
            "Retained counts are not all HA reads, evaluations or pre-retention events.",
        ],
    }


def _chains(
    rows: list[dict[str, Any]], interval: HistoryInterval
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    decisions = [
        r
        for r in rows
        if fact_type_matches("reaction.decision.*", r["fact"].fact_type) and r["fact"].how.available
    ]
    targets = [r for r in rows if r["fact"].fact_type == "actuator.target_lifecycle"]
    by_step: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in targets:
        by_step[row["fact"].value["apply_step_id"]].append(row)
    anomalies: list[dict[str, object]] = []
    chains: list[dict[str, object]] = []
    for step, phases in sorted(by_step.items()):
        anomaly_start = len(anomalies)
        phases.sort(key=lambda row: (row["cycle_id"], row["ordinal"], row["run_id"]))
        names = [row["fact"].value["phase"] for row in phases]
        base = next((row for row in phases if row["fact"].value["phase"] == "decision"), None)
        if len(names) != len(set(names)):
            anomalies.append(_finding("duplicate_phase", apply_step_id=step))
        if base is None:
            anomalies.append(_finding("phase_without_decision", apply_step_id=step))
        if base is not None and names[0] != "decision":
            anomalies.append(_finding("phase_before_decision", apply_step_id=step))
        if (
            any(
                row["fact"].value["phase"] == "complete_observation"
                for row in phases[names.index("closed") + 1 :]
            )
            if "closed" in names
            else False
        ):
            anomalies.append(_finding("complete_after_closed", apply_step_id=step))
        if base is not None and any(
            tuple(
                row["fact"].value[name]
                for name in (
                    "reaction_id",
                    "configuration_generation_id",
                    "reaction_activation_id",
                    "actuator_id",
                    "controlled_channel",
                )
            )
            != tuple(
                base["fact"].value[name]
                for name in (
                    "reaction_id",
                    "configuration_generation_id",
                    "reaction_activation_id",
                    "actuator_id",
                    "controlled_channel",
                )
            )
            for row in phases
        ):
            anomalies.append(_finding("phase_identity_mismatch", apply_step_id=step))
        coherent = len(anomalies) == anomaly_start and all(row["operation_valid"] for row in phases)
        if not any(_within(row["fact"].when, interval) for row in phases):
            continue
        link = "link_not_provable"
        if base is not None:
            val = base["fact"].value
            if any(
                (
                    d["fact"].value["reaction_id"],
                    d["fact"].value["configuration_generation_id"],
                    d["fact"].value["reaction_activation_id"],
                    d["fact"].how.source.correlation_id,
                )
                == (
                    val["reaction_id"],
                    val["configuration_generation_id"],
                    val["reaction_activation_id"],
                    base["fact"].how.source.correlation_id,
                )
                for d in decisions
            ):
                link = "matched"
        chains.append(
            {
                "apply_step_id": step,
                "decision_link": link,
                "phases": names,
                "complete_observation": coherent and "complete_observation" in names,
                "physical_confirmation": coherent and "complete_observation" in names,
                "service_completed_is_execution_only": True,
                "decision_kind": base["fact"].value["decision_kind"] if base else None,
            }
        )
    return chains, anomalies


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--to", dest="end", required=True)
    args = parser.parse_args(argv)
    try:
        interval = HistoryInterval(
            validate_instant(args.start), validate_instant(args.end), True, False
        )
        if interval.empty or not args.db.is_file():
            raise ValueError("invalid_interval_or_copy")
        copy_path = args.db.resolve()
        has_wal = Path(f"{copy_path}-wal").exists()
        uri = f"{copy_path.as_uri()}?mode=ro" + ("" if has_wal else "&immutable=1")
        with sqlite3.connect(uri, uri=True) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            result = audit(db, interval)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 1 if result["anomalies"] or result["rejected_rows"] else 0
    except (ValueError, TypeError, sqlite3.Error, OSError) as exc:
        print(
            json.dumps({"error": type(exc).__name__, "detail": str(exc)[:160]}, sort_keys=True),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
