"""Selected A2 in-flight owner probe, membership and queue-ack mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "omit_old_boundary_admission",
        "admission = self._queue.admit_boundary(self._old_boundary)",
        "admission = self._queue.admit(self._old_facts[0].prepared)",
        "global_overflow_reconciles_inflight",
    ),
    (
        "claim_evicted_boundary_retained",
        "self._lost_boundaries.add(discarded.cycle_id)",
        "pass",
        "global_overflow_reconciles_inflight",
    ),
    (
        "retain_settled_exact_predecessor_chain",
        "self._attempted_loss_count = 0\n                self._next_write = None\n                self._next_attempted = False",
        "self._attempted_loss_count = 0\n                self._next_write = self._next_write\n                self._next_attempted = False",
        "many_matched_followups_release_exact_predecessor_chains",
    ),
    (
        "omit_inflight_baseline_seed",
        "seeds=tuple(\n                    sorted(\n                        self._seeds.values(),",
        "seeds=tuple(\n                    sorted(\n                        (),",
        "inflight_global_baseline_seed_retries_absent_batch_atomically",
    ),
    (
        "skip_exact_prefix_before_late_cycle",
        "return self._dispatch_exact_followup(prefix_only=True)",
        "return self._dispatch_exact_followup(prefix_only=False)",
        "repeated_lost_receipts_settle_exact_prefix_before_later_cycle",
    ),
    (
        "ack_late_loss_without_durable_write",
        "self._queue.acknowledge(queue_attempt, preserve_losses=self._next_prefix_only)",
        "self._queue.acknowledge(queue_attempt, preserve_losses=False)",
        "exact_prefix_keeps_late_global_loss_pending_until_its_write",
    ),
    (
        "restore_linear_binding_lookup",
        "binding = self._bindings_by_stream.get(\n            (prepared.candidate.kind, prepared.fact.fact_type, prepared.fact.where)\n        )",
        "binding = next((item for item in self._bindings if (item.kind, item.fact_type, item.where) == (prepared.candidate.kind, prepared.fact.fact_type, prepared.fact.where)), None)",
        "inflight_binding_lookup_stays_bounded_with_many_staged_streams",
    ),
    (
        "misclassify_old_audit_as_fact",
        "self._old_appends.register_append(order, accounting_kind)",
        'self._old_appends.register_append(order, "fact")',
        "inflight_audit_event_has_its_own_written_or_loss_obligation",
    ),
    (
        "misclassify_later_audit_as_fact",
        "self._next_appends.register_append(order, accounting_kind)",
        'self._next_appends.register_append(order, "fact")',
        "later_audit_event_is_accounted_independently",
    ),
    (
        "forget_reusable_inventory_boundary",
        "self._start_sequence = self._inventory.through_sequence",
        "pass",
        "owner_reuses_after_clean_cycle_success_without_overflow",
    ),
    (
        "block_admission_after_uncertain_followup",
        "if self._blocked or (self._old_active is None and not self._old_settled):",
        "if self._blocked or (self._old_active is None and not self._old_settled) or self._next_write is not None:",
        "multiple_completed_cycles_reconcile",
    ),
    (
        "forget_settled_predecessor_boundary",
        "self._start_sequence += (\n                    len(self._old_facts)",
        "self._start_sequence += (\n                    0 * len(self._old_facts)",
        "late_loss_free_cycle_does_not_require_acknowledged_prior_loss",
    ),
    (
        "omit_later_completed_cycle_batch",
        "self._run_id,\n                self._next_markers,\n                self._next_facts.values(),",
        "self._run_id,\n                self._next_markers[:1],\n                self._next_facts.values(),",
        "multiple_completed_cycles_reconcile",
    ),
    (
        "assign_retained_fact_to_first_cycle",
        "group = by_cycle.get(record.order.cycle_id)",
        "group = by_cycle.get(markers[0][0].cycle_id)",
        "many_completed_cycles_persist_each_retained_fact_and_marker",
    ),
    (
        "skip_next_cycle_instant_check",
        "if self._next_cycle_when != completed.input_barrier.when:",
        "if False:",
        "next_cycle_rejects_wrong_fact_instant",
    ),
    (
        "omit_later_cycle_marker_accounting",
        "for marker, item in self._next_markers",
        "for marker, item in self._next_markers[:1]",
        "multiple_completed_cycles_reconcile",
    ),
    (
        "omit_global_epoch_id_from_followup",
        "epoch_id=self._epoch_id if queue_attempt.global_loss is not None else None,\n                seeds=tuple(\n                    sorted(\n                        self._seeds.values(),",
        "epoch_id=None,\n                seeds=tuple(\n                    sorted(\n                        self._seeds.values(),",
        "global_overflow_reconciles_inflight",
    ),
    (
        "ignore_global_old_loss_coverage",
        "global_loss.first_lost_at <= record.when <= global_loss.last_lost_at",
        "False",
        "global_overflow_reconciles_inflight",
    ),
    (
        "skip_uncertain_followup_probe",
        "if self._next_uncertain:\n            exact = await self._probe_uncertain_followup()",
        "if self._next_uncertain:\n            exact = False",
        "uncertain_followup_replays_or_proves_exact_commit",
    ),
    (
        "treat_absent_followup_as_exact",
        'return completion.value == "exact"',
        "return True",
        "uncertain_followup_replays_or_proves_exact_commit",
    ),
    (
        "lose_cancelled_probe_handle",
        "self._probe_active = probe",
        "pass",
        "cancelled_probe_wait_resumes_same_worker_completion",
    ),
    (
        "force_exact_prior_probe",
        "probe_cycle_batch(connection, prior_cycle), False",
        '"exact", False',
        "evicted_old_fact_uses_probed_durability",
    ),
    (
        "omit_absent_old_marker",
        'if (\n                    (prior_status == "absent" and not old_lost)\n                    or retained_old\n                    or (self._old_boundary in queue_attempt.boundaries)\n                ):',
        "if False:",
        "evicted_old_fact_uses_probed_durability",
    ),
    (
        "claim_lost_old_fact_written",
        'if prior_status == "exact" or not record.discarded\n                        else "loss_declared",',
        'if prior_status == "exact" or not record.discarded\n                        else "written",',
        "evicted_old_fact_uses_probed_durability",
    ),
    (
        "omit_retained_old_lease_membership",
        "expected_retained = tuple(\n                record.prepared\n                for record in (*self._old_facts, *self._next_facts.values())",
        "expected_retained = tuple(\n                record.prepared\n                for record in self._next_facts.values()",
        "partially_evicted_original_cycle",
    ),
    (
        "omit_partial_old_exact_batch_reference",
        'if (\n                    (prior_status == "absent" and not old_lost)\n                    or retained_old\n                    or (self._old_boundary in queue_attempt.boundaries)\n                ):',
        'if prior_status == "absent" and not old_lost:',
        "partially_evicted_original_cycle",
    ),
    (
        "ignore_independent_audit",
        "if self._inventory.through_sequence != expected:",
        "if False:",
        "independent_audit_blocks_inflight",
    ),
    (
        "omit_followup_queue_ack",
        "self._queue.acknowledge(queue_attempt, preserve_losses=self._next_prefix_only)",
        "pass",
        "evicted_old_fact_uses_probed_durability",
    ),
    (
        "retain_unattempted_evicted_fact",
        "del self._next_facts[record.order]",
        "pass",
        "long_inflight_outage_drops_unattempted_evicted_fact_records",
    ),
    (
        "retain_proved_absent_attempted_fact",
        "if proved_absent:\n                for record in tuple(self._next_facts.values()):",
        "if False:\n                for record in tuple(self._next_facts.values()):",
        "repeated_absent_followups_release_evicted_attempted_facts",
    ),
    (
        "omit_compact_forgotten_membership",
        "self._forgotten_through or 0, record.obligation.sequence",
        "self._forgotten_through or 0, 0",
        "long_inflight_outage_drops_unattempted_evicted_fact_records",
    ),
    (
        "retain_settled_followup_facts",
        "del self._next_facts[order]",
        "pass",
        "late_loss_free_cycle_does_not_require_acknowledged_prior_loss",
    ),
    (
        "discard_late_loss_coverage",
        "self._lost_by_stream = self._late_lost_by_stream",
        "self._lost_by_stream = {}",
        "late_loss_free_cycle_does_not_require_acknowledged_prior_loss",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/inflight_eviction_owner.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-inflight-owner-mutants-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_inflight_eviction_owner.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "In-flight owner mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"In-flight owner mutation target changed: {name}")
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print(f"killed: {name}")
            source.write_text(original)


if __name__ == "__main__":
    main()
