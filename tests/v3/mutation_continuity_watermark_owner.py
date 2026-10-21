"""Selected owner mutants for A3 matched-prefix and uncertain-write rules."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/continuity_watermark_owner.py"
TEST = "tests/v3/storage/test_continuity_watermark_owner.py"
MUTATIONS = (
    (
        "skip_pending_prefix",
        "previously_accounted_through=self._inventory.retired_through,",
        "previously_accounted_through=self._inventory.through_sequence,",
        "test_empty_period_and_accounted_hold_loss_advance_only_after_receipt",
    ),
    (
        "replace_uncertain_intent",
        'if self._pending is not None:\n            raise RuntimeError("Retry the original uncertain watermark first")',
        'if False and self._pending is not None:\n            raise RuntimeError("Retry the original uncertain watermark first")',
        "test_uncertain_write_retries_same_boundary_before_new_tick",
    ),
    (
        "forget_prefix_retirement",
        "self._inventory.retire_accounted_through(barrier.through_sequence)",
        "pass  # mutated: omit matched prefix retirement",
        "test_empty_period_and_accounted_hold_loss_advance_only_after_receipt",
    ),
    (
        "retry_without_failed_worker_reopen",
        "return self._submit(retry_failed=True)",
        "return self._submit(retry_failed=False)",
        "test_uncertain_write_retries_same_boundary_before_new_tick",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-a3-watermark-mutants-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / SOURCE
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            TEST,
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
                "Owner mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Owner mutation target changed: " + name)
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
                    "Owner mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
