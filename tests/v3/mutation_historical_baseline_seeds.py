"""Selected mutants for durable historical baseline provenance."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/sqlite_baseline_validity.py"
TEST = "tests/v3/storage/test_sqlite_baseline_validity.py"
MUTATIONS = (
    (
        "omit_historical_seed",
        "if history_changed:\n            connection.execute(",
        "if False and history_changed:\n            connection.execute(",
        "test_first_historical_seed_survives_newer_seed_and_next_global_epoch",
    ),
    (
        "replace_first_with_later",
        "history_changed = new_seed < old_seed",
        "history_changed = new_seed > old_seed",
        "test_first_historical_seed_survives_newer_seed_and_next_global_epoch",
    ),
    (
        "ignore_new_invalidation",
        "else:\n                history_changed = True\n        else:\n            history_changed = True",
        "else:\n                history_changed = False\n        else:\n            history_changed = True",
        "test_new_invalidation_replaces_first_seed_only_for_its_epoch",
    ),
    (
        "accept_historical_identity_collision",
        "if new_seed == old_seed and earliest[2:] != desired[3:]:",
        "if False and new_seed == old_seed and earliest[2:] != desired[3:]:",
        "test_historical_first_seed_rejects_equal_position_from_other_run",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-historical-seed-mutants-") as directory:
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
            raise SystemExit("Seed mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Seed mutation target changed: " + name)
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
                    "Seed mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
