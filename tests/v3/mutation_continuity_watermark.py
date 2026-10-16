"""Continuity watermark immutable-operation and accounting mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "ContinuityWatermarkResult_frozen",
        "sqlite_continuity_watermark.py",
        "@dataclass(frozen=True, slots=True)\nclass ContinuityWatermarkResult:",
        "@dataclass(frozen=False, slots=True)\nclass ContinuityWatermarkResult:",
        "test_operation_and_result_are_frozen_slotted_and_malformed_proof_rejects",
    ),
    (
        "ContinuityWatermarkResult_slots",
        "sqlite_continuity_watermark.py",
        "@dataclass(frozen=True, slots=True)\nclass ContinuityWatermarkResult:",
        "@dataclass(frozen=True, slots=False)\nclass ContinuityWatermarkResult:",
        "test_operation_and_result_are_frozen_slotted_and_malformed_proof_rejects",
    ),
    (
        "ContinuityWatermarkWrite_frozen",
        "sqlite_continuity_watermark.py",
        "@dataclass(frozen=True, slots=True)\nclass ContinuityWatermarkWrite:",
        "@dataclass(frozen=False, slots=True)\nclass ContinuityWatermarkWrite:",
        "test_operation_and_result_are_frozen_slotted_and_malformed_proof_rejects",
    ),
    (
        "ContinuityWatermarkWrite_slots",
        "sqlite_continuity_watermark.py",
        "@dataclass(frozen=True, slots=True)\nclass ContinuityWatermarkWrite:",
        "@dataclass(frozen=True, slots=False)\nclass ContinuityWatermarkWrite:",
        "test_operation_and_result_are_frozen_slotted_and_malformed_proof_rejects",
    ),
    (
        "bypass_accounting",
        "sqlite_continuity_watermark.py",
        "if not continuity_barrier_accounted(",
        "if False and not continuity_barrier_accounted(",
        "test_accounting_resolution_inventory_decision_table",
    ),
    (
        "forget_owned_barrier",
        "sqlite_continuity_watermark.py",
        "barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)",
        "pass",
        "test_composition_uses_same_owned_barrier_for_check_and_operation",
    ),
    (
        "replay_reported_as_mutation",
        "sqlite_continuity_watermark.py",
        "return ContinuityWatermarkResult(self.observed_at, False)",
        "return ContinuityWatermarkResult(self.observed_at, True)",
        "test_durable_watermark_never_regresses_and_exact_retry_is_noop",
    ),
    (
        "schema_allows_second_slot",
        "sqlite_continuity_watermark.py",
        "CHECK(slot = 1)",
        "CHECK(slot IN (1, 2))",
        "test_schema_enforces_single_watermark_slot_and_non_null_instant",
    ),
    (
        "schema_allows_null_time",
        "sqlite_continuity_watermark.py",
        "observed_at TEXT NOT NULL",
        "observed_at TEXT",
        "test_schema_enforces_single_watermark_slot_and_non_null_instant",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-continuity-watermark-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/pending_facts.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_sqlite_continuity_watermark.py",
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
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Pending-fact mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, filename, target, replacement, expected in MUTATIONS:
            source = work / "custom_components/heima/v3/storage" / filename
            original = (root / "custom_components/heima/v3/storage" / filename).read_text()
            if original.count(target) != 1:
                raise SystemExit("Pending-fact mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Pending-fact mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)
        source.write_text(original)


if __name__ == "__main__":
    main()
