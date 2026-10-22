"""Selected A4/C1 Recovery generation cutover coordination mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "accept_mismatched_entries",
        "        if entries.observation_set != handoff.observation_set:",
        "        if False:",
    ),
    (
        "omit_checkpoint_cutover",
        "        self._checkpoint.replace_observation_set(\n            entries,\n            active_channels,\n            current_targets=self._targets.snapshot(),\n        )",
        "        pass",
    ),
    (
        "keep_stale_targets",
        "        self._targets.retain_compatible(active_channels)",
        "        pass",
    ),
    (
        "keep_stale_cycle_set",
        "        self._cycle.replace_observation_set(handoff.observation_set, stored)",
        "        pass",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-coordination-mutations-") as directory:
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
            "tests/v3/runtime/test_recovery_generation_cutover.py",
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
                "Recovery coordination baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / "custom_components/heima/v3/runtime/recovery_generation_cutover.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery coordination mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery coordination mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
