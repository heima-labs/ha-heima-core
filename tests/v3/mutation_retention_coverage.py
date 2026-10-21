"""Selected semantic mutants for stream-scoped retention rules."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/retention_coverage.py"
TEST = "tests/v3/storage/test_retention_coverage.py"
MUTATIONS = (
    (
        "ignore_time_floor",
        "if floor is None or request.start < floor:",
        "if floor is None:",
        "test_event_time_floor_and_early_marker_boundaries",
    ),
    (
        "accept_event_at_early_prune",
        "request.start <= marker",
        "request.start < marker",
        "test_event_time_floor_and_early_marker_boundaries",
    ),
    (
        "accept_missing_state_predecessor",
        "if predecessor is None or predecessor > request.start:",
        "if predecessor is not None and predecessor > request.start:",
        "test_state_needs_predecessor_and_early_pruning_before_it",
    ),
    (
        "accept_pruned_predecessor",
        "marker >= predecessor",
        "marker > predecessor",
        "test_state_needs_predecessor_and_early_pruning_before_it",
    ),
    (
        "trust_unknown_metadata",
        "if not metadata_trustworthy:",
        "if False:",
        "test_multi_stream_retention_is_independent_and_conjunctive",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-retention-mutants-") as directory:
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
                "Retention mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Retention mutation target changed: " + name)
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
                    "Retention mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
