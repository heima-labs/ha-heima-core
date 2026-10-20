"""Targeted semantic mutants for the accounting inventory and drain proof."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "retain_discarded_item_object",
        "del self._items[item.sequence]",
        "pass",
        "many_discarded_obligations_remain_pending",
    ),
    (
        "ignore_forgotten_sql_membership",
        "if result.value.forgotten_through != forgotten_through:",
        "if False:",
        "forgotten_boundary_requires_exact_sql_membership",
    ),
    (
        "forget_active_writer_item",
        "if item.sequence in self._active_items:",
        "if False:",
        "active_writer_item_cannot_be_forgotten",
    ),
    (
        "resolve_retained_item_as_loss",
        "(sequence, sequence) for sequence in self._items if sequence <= through",
        "(sequence, sequence) for sequence in () if sequence <= through",
        "generated_forgotten_loss_proof_preserves",
    ),
    (
        "admit_after_freeze",
        'if self._drain_barrier is not None:\n            raise RuntimeError("Accounting admission is frozen for orderly drain")',
        'if False:\n            raise RuntimeError("Accounting admission is frozen for orderly drain")',
        "orderly_drain_distinguishes_written",
    ),
    (
        "forget_matched_loss",
        'if resolution.outcome == "loss_declared":',
        "if False:",
        "orderly_drain_distinguishes_written",
    ),
    (
        "ignore_pending_work",
        'if self._active is not None or any(entry.outcome == "pending" for entry in self.ranges()):',
        "if False:",
        "orderly_drain_issues_proof_only_after",
    ),
    (
        "ignore_incomplete_inventory",
        "if not inventory_complete:",
        "if False:",
        "orderly_drain_issues_proof_only_after",
    ),
    (
        "ignore_producer_blocker",
        'if producer_blocked_at is not None:\n            raise RuntimeError("Orderly drain has a blocked producer")',
        'if False:\n            raise RuntimeError("Orderly drain has a blocked producer")',
        "orderly_drain_issues_proof_only_after",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/accounting_inventory.py")
    with tempfile.TemporaryDirectory(prefix="heima-orderly-drain-mutations-") as directory:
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
            "tests/v3/storage/test_accounting_inventory.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(work / "hypothesis"),
        }
        baseline = subprocess.run(
            command,
            check=False,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
        )
        if baseline.returncode != 0:
            raise SystemExit("Orderly drain baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Orderly drain mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                check=False,
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Orderly drain mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
