"""Selected semantic mutants for ordinary time pruning."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEST = "tests/v3/storage/test_time_pruning.py"
MUTATIONS = (
    (
        "custom_components/heima/v3/storage/time_pruning.py",
        "evict_latest_state",
        'row.kind == "state"',
        "False",
        "test_no_deletion_leaves_no_irreversible_cutoff",
    ),
    (
        "custom_components/heima/v3/storage/time_pruning.py",
        "retain_old_event",
        "if row.fact.when >= cutoff:",
        'if row.fact.when >= cutoff or row.kind == "event":',
        "test_time_prunes_superseded_state_and_old_event_but_protects_stable_state",
    ),
    (
        "custom_components/heima/v3/storage/time_pruning.py",
        "omit_durable_cutoff",
        "AdvanceTimePruningFloor(item.fact_type, cutoff)(connection)",
        "pass",
        "test_time_prunes_superseded_state_and_old_event_but_protects_stable_state",
    ),
    (
        "custom_components/heima/v3/storage/retained_fact_inventory.py",
        "trust_wrong_kind",
        "if binding is None or binding[1] != kind or type(binding[0]) is not str:",
        "if False:",
        "test_conflicting_kind_fails_closed_before_any_deletion",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-time-prune-mutants-") as directory:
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
            raise SystemExit("Time pruning baseline failed:\n" + baseline.stdout + baseline.stderr)
        for path, name, target, replacement, expected in MUTATIONS:
            source = work / path
            original = source.read_text()
            if original.count(target) != 1:
                raise SystemExit("Time pruning mutation target changed: " + name)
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
                    "Time pruning mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
