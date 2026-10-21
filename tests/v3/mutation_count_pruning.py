"""Selected semantic mutants for per-type count pruning."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/count_pruning.py"
TEST = "tests/v3/storage/test_count_pruning.py"
MUTATIONS = (
    (
        "choose_newest_victims",
        "victims = eligible[:excess]",
        "victims = eligible[-excess:]",
        "test_count_prunes_oldest_superseded_state_only_and_marks_its_stream",
    ),
    (
        "omit_early_pruning_markers",
        "EarlyPruningWrite(\n                    tuple(EarlyPruningMarker(row.stream_ref, row.fact.when) for row in victims)\n                )(connection)",
        "pass",
        "test_count_prunes_oldest_superseded_state_only_and_marks_its_stream",
    ),
    (
        "choose_oldest_state_as_latest",
        "if previous is None or row.chronology > previous.chronology:",
        "if previous is None or row.chronology < previous.chronology:",
        "test_count_prunes_oldest_superseded_state_only_and_marks_its_stream",
    ),
    (
        "permit_ceiling_above_hard_limit",
        "self.limit <= DEFAULT_COUNT_CEILING",
        "self.limit <= DEFAULT_COUNT_CEILING + 1",
        "test_ceiling_cannot_exceed_specified_hard_limit",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-count-prune-mutants-") as directory:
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
            raise SystemExit("Count pruning baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Count pruning mutation target changed: " + name)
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
                    "Count pruning mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
