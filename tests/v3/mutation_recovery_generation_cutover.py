"""Selected live Recovery generation-cutover mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "allow_inflight_cutover",
        '        if self._active is not None or self._pending is not None:\n            raise RuntimeError("Settle the prior checkpoint before generation cutover")',
        '        if False:\n            raise RuntimeError("Settle the prior checkpoint before generation cutover")',
    ),
    (
        "retain_target_for_removed_member",
        "            in members\n            and active_channels.get(",
        "                and active_channels.get(",
    ),
    (
        "accept_wrong_fingerprint_or_policy",
        "            == (\n                entry.snapshot.actuator_configuration_fingerprint,",
        "            != (\n                entry.snapshot.actuator_configuration_fingerprint,",
    ),
    (
        "reuse_old_critical_entries",
        "        self._current = entries\n        self._current_targets = prepared_targets",
        "        self._current = self._committed\n        self._current_targets = prepared_targets",
    ),
    (
        "resurrect_invalidated_target_on_immediate",
        "        self._pending = (when, self._current, self._immediate_targets)",
        "        self._pending = (when, self._current, self._committed_targets)",
    ),
    (
        "resurrect_target_after_consecutive_cutovers",
        "        immediate_targets = _compatible_targets(self._immediate_targets, members, active_channels)",
        "        immediate_targets = _compatible_targets(self._committed_targets, members, active_channels)",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-cutover-mutations-") as directory:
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
            "tests/v3/storage/test_recovery_checkpoint_owner.py",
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
                "Recovery cutover baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / "custom_components/heima/v3/storage/recovery_checkpoint_owner.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery cutover mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery cutover mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
