"""Selected semantic mutants for stream-scoped early-pruning metadata."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/sqlite_retention_markers.py"
TEST = "tests/v3/storage/test_sqlite_retention_markers.py"
MUTATIONS = (
    (
        "allow_marker_to_move_backwards",
        "stream_early_pruning_v1.last_early_pruning_at,\n                       excluded.last_early_pruning_at",
        "excluded.last_early_pruning_at,\n                       excluded.last_early_pruning_at",
        "test_markers_use_evicted_instant_and_never_move_backwards",
    ),
    (
        "accept_unbound_marker",
        "if not bound:",
        "if False:",
        "test_unbound_stream_cannot_record_early_pruning",
    ),
    (
        "trust_unproven_floor",
        "trustworthy = self.metadata_floor_trustworthy",
        "trustworthy = True",
        "test_absent_marker_is_distinct_from_unknown_floor_or_binding",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-retention-marker-mutants-") as directory:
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
                "Retention marker baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Retention marker mutation target changed: " + name)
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
                    "Retention marker mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
