"""Selected A4 Recovery cycle-boundary mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "adapters/ha/recovery_cycle.py",
        "skip_immediate_normal_checkpoint",
        "            await self._cadence.write_immediate_normal(barrier.when)",
        "            pass  # mutant skips the required immediate write",
    ),
    (
        "adapters/ha/recovery_cycle.py",
        "accept_stale_reconciliation_view",
        "        if view is not self._last_view:",
        "        if False:",
    ),
    (
        "adapters/ha/recovery_cycle.py",
        "accept_prior_generation_view",
        "        if (\n            self._cycle.observation_set != self._last_view_set\n"
        "            or self._checkpoint.observation_set != self._last_view_set\n        ):",
        "        if False:",
    ),
    (
        "storage/recovery_checkpoint_owner.py",
        "expose_unflushed_target",
        "        return tuple(entry.snapshot for entry in self._immediate_targets.entries)",
        "        return tuple(entry.snapshot for entry in self._current_targets.entries)",
    ),
    (
        "adapters/ha/recovery_cycle.py",
        "accept_wrong_cadence_owner",
        "        if cadence.checkpoint is not checkpoint:",
        "        if False:",
    ),
    (
        "runtime/recovery_cycle_owner.py",
        "read_baselines_on_every_cycle",
        "            baselines = eligible_baselines() if decision.reconciliation_ready else ()",
        "            baselines = eligible_baselines()",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-cycle-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_recovery_cycle.py",
            "tests/v3/runtime/test_recovery_cycle_owner.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(work)}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit(
                "Recovery cycle baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for relative, name, old, new in MUTATIONS:
            source = work / "custom_components/heima/v3" / relative
            original = source.read_text()
            if original.count(old) != 1:
                raise SystemExit("Recovery cycle mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery cycle mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
