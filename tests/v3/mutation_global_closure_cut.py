"""Targeted semantic mutants for the CA4-117 queue append cut."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "allow_pending_prefix",
        "if any((order.cycle_id, order.ordinal) <= cut for order in self._pending.pending_orders):",
        "if False:",
        "closure_cannot_start",
    ),
    (
        "ordinary_later_loss",
        "new_epoch = self._closing is not None and self._global is None and bool(plan.discarded)",
        "new_epoch = False",
        "ordinary_later_eviction",
    ),
    (
        "skip_opening_gate",
        "if self._closing is not None or self._opening_required:",
        "if self._closing is not None:",
        "ordinary_later_eviction",
    ),
    (
        "forget_opening_requirement",
        "self._opening_required = True",
        "self._opening_required = False",
        "closure_cut_keeps",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fact_retry_queue.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-global-cut-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / relative
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_fact_retry_queue.py",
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
            raise SystemExit("Global-cut baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Global-cut mutation target changed: " + name)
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
                    "Global-cut mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
