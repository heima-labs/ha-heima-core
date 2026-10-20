"""Selected A2 queue/SQLite composition mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_absent_prior_without_lost_marker",
        "if retained_prior is None and self.lost_prior_boundary is None:",
        "if False:",
        "absent_prior_cycle_can_declare_its_evicted_boundary",
    ),
    (
        "ignore_leased_cycle_boundary",
        "and not self._committed_boundary(boundary.marker):",
        "and False:",
        "leased_boundary_requires_exact_cycle_marker_in_sql_batch",
    ),
    (
        "skip_iterative_prior_probe",
        'if _probe_queue_batch_one(connection, prior) != "exact":',
        "if False:",
        "generated_predecessor_chain_requires_each_exact_cycle",
    ),
    (
        "reject_absent_inflight_seed_epoch",
        'if all(state == "absent" for state in states) and not any(present_losses):',
        'if False and all(state == "absent" for state in states) and not any(present_losses):',
        "absent_opening_batch_with_seed_has_no_stale_epoch",
    ),
    (
        "claim_absent_cycle_only_batch_exact",
        'return "absent"\n    if stale_seed_epoch:',
        'return "exact"\n    if stale_seed_epoch:',
        "cycle_only_queue_batch_probe",
    ),
    (
        "skip_committed_predecessor_sql_proof",
        'and probe_queue_batch(connection, self.committed_prior) != "exact"',
        "and False",
        "later_lease_proves_uncertain_prior",
    ),
    (
        "accept_duplicate_baseline_seed_key",
        "if identity in seen_seed_keys:",
        "if False:",
        "refuses_two_baseline_seeds_for_one_key",
    ),
    (
        "accept_missing_seed_reference_probe",
        "present_losses.append(stored_seed == desired_seed)",
        "present_losses.append(True)",
        "seed_queue_batch_probe_requires_exact_validity_reference",
    ),
    (
        "ignore_stale_seed_epoch_probe",
        "stale_seed_epoch |= latest != expected_epoch",
        "stale_seed_epoch = False",
        "seed_queue_batch_probe_requires_exact_validity_reference",
    ),
    (
        "ignore_conflicting_global_epoch_probe",
        "if rows and rows != (expected_global,):",
        "if False:",
        "global_queue_batch_probe_rejects_changed_epoch",
    ),
    (
        "rewrite_partial_exact_old_cycle",
        'self.prior_status == "exact"\n                and self.prior_cycle is not None',
        "False\n                and self.prior_cycle is not None",
        "partial_old_cycle",
    ),
    (
        "claim_absent_stream_batch_exact",
        'return "absent"\n    if stale_seed_epoch:',
        'return "exact"\n    if stale_seed_epoch:',
        "stream_queue_batch_probe_requires_complete_exact_commit",
    ),
    (
        "ignore_missing_stream_loss_in_probe",
        "or not all(present_losses):",
        ":",
        "stream_queue_batch_probe_requires_complete_exact_commit",
    ),
    (
        "accept_uncovered_prior_loss",
        "if not (globally_covered or stream_covered):",
        "if False:",
        "absent_prior_cycle_requires_loss_marker",
    ),
    (
        "skip_prior_atomic_recheck",
        "if observed != self.prior_status:",
        "if False:",
        "changed_prior_cycle_probe_aborts",
    ),
    (
        "ignore_cycle_order",
        "if previous_cycle is not None and batch.marker.cycle_id <= previous_cycle:",
        "if False:",
        "multi_cycle_queue_snapshot_rejects",
    ),
    (
        "omit_later_cycle_write",
        "changed = batch(connection).inserted or changed",
        "changed = (batch(connection).inserted or changed) if batch is self.cycle_batches[0] else changed",
        "one_queue_lease_can_commit_two_completed_cycles",
    ),
    (
        "accept_equal_copy",
        "actual is not scheduled[scheduled_index]",
        "False",
        "original_leased_reference",
    ),
    (
        "omit_global_invalidation",
        "changed = GlobalEpochWrite(self.epoch_id, marker)(connection) or changed",
        "changed = changed",
        "global_opening_and_fresh_baseline",
    ),
    (
        "omit_stream_loss",
        "changed = StreamLossWrite(self.attempt.stream_losses)(connection) or changed",
        "changed = changed",
        "late_overflow_survives",
    ),
    (
        "omit_baseline_seed",
        "changed = seed(connection) or changed",
        "changed = changed",
        "global_opening_and_fresh_baseline",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/sqlite_queue_attempt_batch.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-a2-queue-mutants-") as directory:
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
            "tests/v3/storage/test_sqlite_queue_attempt_batch.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit("Mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Queue batch mutation target changed: {name}")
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
