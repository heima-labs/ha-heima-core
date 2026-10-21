"""Selected semantic mutants for per-type retention time floors."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEST = "tests/v3/storage/test_retention_time_floors.py"
MUTATIONS = (
    (
        "custom_components/heima/v3/storage/retention_time_floors.py",
        "ignore_longer_requirement",
        "if validated.seconds > longest.seconds:",
        "if False:",
        "test_default_and_longer_requirement_set_effective_floor",
    ),
    (
        "custom_components/heima/v3/storage/retention_time_floors.py",
        "ignore_prior_pruning",
        "return max(target_instant, last_time_prune_cutoff)",
        "return target_instant",
        "test_prior_pruning_floor_survives_a_later_longer_declaration",
    ),
    (
        "custom_components/heima/v3/storage/sqlite_retention_time_floors.py",
        "move_pruning_floor_backwards",
        "fact_type_time_pruning_v1.last_cutoff, excluded.last_cutoff",
        "excluded.last_cutoff, excluded.last_cutoff",
        "test_prior_pruning_floor_survives_a_later_longer_declaration",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-retention-floor-mutants-") as directory:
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
            raise SystemExit(
                "Retention floor baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for path, name, target, replacement, expected in MUTATIONS:
            source = work / path
            original = source.read_text()
            if original.count(target) != 1:
                raise SystemExit("Retention floor mutation target changed: " + name)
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
                    "Retention floor mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
