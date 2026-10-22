"""Selected immutable Recovery view and barrier mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "ignore_reconciliation_gate",
        "    baselines = eligible_baselines if decision.reconciliation_ready else ()\n",
        "    baselines = eligible_baselines\n",
    ),
    (
        "ignore_target_in_fingerprint",
        "return sha256(canonical_json_bytes([state, episode_id, baselines])).hexdigest()",
        "return sha256(canonical_json_bytes([state, episode_id, ()])).hexdigest()",
    ),
    (
        "accept_noncanonical_facet_value",
        "        if canonical != self.value:\n",
        "        if False:\n",
    ),
    (
        "accept_duplicate_channel",
        "        if keys != tuple(sorted(set(keys))):\n",
        "        if False:\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-view-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/contracts/recovery_view.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/contracts/test_recovery_view.py",
            "tests/v3/runtime/test_recovery_cycle_owner.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit("Recovery view baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery view mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery view mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
