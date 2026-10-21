"""Selected semantic mutants for the durable global overflow reader."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/read_global_queue_coverage.py"
TEST = "tests/v3/storage/test_read_global_queue_coverage.py"
MUTATIONS = (
    (
        "omit_global_gap",
        'gaps.append(\n                ObservationGap(HistoryInterval(first, closure, True, False), "queue_overflow")\n            )',
        "pass",
        "test_closed_epoch_event_recovers_at_closure_but_unseeded_state_does_not",
    ),
    (
        "treat_unseeded_state_as_complete",
        "if end > first:",
        "if seed_when is not None and end > first:",
        "test_closed_epoch_event_recovers_at_closure_but_unseeded_state_does_not",
    ),
    (
        "ignore_seed_fact_kind",
        'fact_row[0] != "state"',
        'fact_row[0] != "event"',
        "test_missing_or_wrong_seed_fact_never_certifies_completeness",
    ),
    (
        "ignore_epoch_invalidation",
        "row[:2] != invalidation",
        "False",
        "test_seed_from_wrong_invalidation_generation_is_unknown",
    ),
    (
        "ignore_time_pruned_seed_ledger",
        "if fact_row is None:",
        "if False:",
        "test_time_pruned_seed_ledger_remains_valid_for_later_supported_window",
    ),
    (
        "exclude_exact_count_pruning_marker",
        "marker >= when",
        "marker > when",
        "test_count_pruned_seed_ledger_remains_valid_for_later_window",
    ),
    (
        "accept_unproven_missing_seed_fact",
        'raise ValueError("Historical seed lacks a durable pruning boundary")',
        "pass",
        "test_broken_historical_fact_proof_is_unknown",
    ),
    (
        "ignore_later_epoch_seed",
        "connection, epochs[index:], binding, where_key",
        "connection, epochs[index : index + 1], binding, where_key",
        "test_later_seed_ends_earlier_unseeded_epoch_after_new_invalidation",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-global-reader-mutants-") as directory:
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
                "Global reader mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Global reader mutation target changed: " + name)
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
                    "Global reader mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
