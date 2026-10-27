"""Selected semantic mutants for durable history record selection."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/history_record_selection.py"
TEST = "tests/v3/storage/test_history_record_selection.py"
MUTATIONS = (
    (
        "omit_start_predecessor",
        "AND json_extract(f.fact_bytes, '$.fact.when') <= ?",
        "AND json_extract(f.fact_bytes, '$.fact.when') < ?",
        "test_state_predecessor_is_latest_at_start_and_changes_keep_append_order",
    ),
    (
        "duplicate_start_state_transition",
        'binding.kind == "state" or not self.request.include_start',
        'binding.kind == "event" or not self.request.include_start',
        "test_state_predecessor_is_latest_at_start_and_changes_keep_append_order",
    ),
    (
        "ignore_orphan_fact",
        "if cursor.fetchone() is not None:",
        "if False:",
        "test_orphan_fact_and_mismatched_cycle_marker_fail_closed",
    ),
    (
        "ignore_marker_mismatch",
        "or decoded.fact.when > validate_instant(completed_at)",
        "or False",
        "test_orphan_fact_and_mismatched_cycle_marker_fail_closed",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-history-selection-mutants-") as directory:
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
                "History selection baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("History selection mutation target changed: " + name)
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
                    "History selection mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
