"""Selected A2 overflow-owner obligation and receipt mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "write_discarded_cycle_marker",
        "if self._marker_retained\n                else ()",
        "if True\n                else ()",
        "global_overflow_declaration_resolves_marker_only_cycle",
    ),
    (
        "misreport_lost_boundary_as_written",
        '"written" if self._marker_retained else "loss_declared"',
        '"written"',
        "global_overflow_declaration_resolves_marker_only_cycle",
    ),
    (
        "omit_baseline_seed_from_atomic_batch",
        "self._seeds.values(),",
        "(),",
        "global_overflow_baseline_seed_settles",
    ),
    (
        "retain_discarded_baseline_seed",
        "del self._seeds[key]",
        "pass",
        "discarded_baseline_seed_does_not_recover_key",
    ),
    (
        "accept_foreign_baseline_reference",
        "record.prepared is seed.item",
        "True",
        "baseline_seed_requires_original_retained_reference",
    ),
    (
        "misclassify_inline_audit",
        "self._appends.register_append(order, accounting_kind)",
        'self._appends.register_append(order, "fact")',
        "inline_audit_event_is_accounted",
    ),
    (
        "accept_state_as_audit",
        'if accounting_kind == "audit" and prepared.candidate.kind != "event":',
        "if False:",
        "audit_accounting_requires_an_event_fact",
    ),
    (
        "omit_discarded_inventory_compaction",
        "self._inventory.forget_discarded(record.item)",
        "pass",
        "long_outage_collapses_discarded_owner_records",
    ),
    (
        "retain_discarded_payload",
        "record = self._facts.pop(order, None)",
        "record = self._facts.get(order)",
        "long_outage_collapses_discarded_owner_records",
    ),
    (
        "omit_queue_ack",
        "            self._queue.acknowledge(queue_attempt)",
        "            pass",
        "overflow_resolves_original_fact",
    ),
    (
        "omit_loss_obligation",
        '                self._loss_items[loss_key] = self._inventory.register("loss")',
        "                pass",
        "overflow_resolves_original_fact",
    ),
    (
        "omit_forgotten_receipt_membership",
        "AccountedSQLResult(resolutions, forgotten_through=self._forgotten_through)",
        "AccountedSQLResult(resolutions, forgotten_through=None)",
        "long_outage_collapses_discarded_owner_records",
    ),
    (
        "ack_failed_writer",
        "        if completion.error is None:",
        "        if True:",
        "precommit_failure_preserves_original_membership",
    ),
    (
        "ignore_independent_audit",
        "        if self._inventory.through_sequence != (",
        "        if False and self._inventory.through_sequence != (",
        "independent_audit_obligation_refuses",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/overflow_cycle_owner.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-overflow-owner-mutants-") as directory:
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
            "tests/v3/storage/test_overflow_cycle_owner.py",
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
                "Overflow owner mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Overflow owner mutation target changed: {name}")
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
