"""Selected semantic mutants for historical evidence composition."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/historical_result.py"
TEST = "tests/v3/storage/test_historical_result.py"
MUTATIONS = (
    (
        "ignore_early_pruning_marker",
        "markers.get(stream.binding.stream_ref),",
        "None,",
        "test_retention_and_observation_are_independent",
    ),
    (
        "ignore_source_coverage",
        "process, (continuity, clock, ordinary_queue, global_queue, source)",
        "process, (continuity, clock, ordinary_queue, global_queue)",
        "test_coverage_combines_process_global_queue_and_source_age_without_loss",
    ),
    (
        "omit_state_predecessor",
        "rows.append(stream.predecessor)",
        "pass",
        "test_complete_result_includes_state_predecessor_and_ordered_event_changes",
    ),
    (
        "allow_omitted_required_stream",
        "if len(chosen) != len(selected) or set(chosen) != set(required):",
        "if False:",
        "test_required_stream_identity_cannot_be_silently_omitted",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-historical-result-mutants-") as directory:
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
                "Historical result baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Historical result mutation target changed: " + name)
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
                    "Historical result mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
