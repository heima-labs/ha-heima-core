"""Selected mutants for source-age gap expiry and durable read floor."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEST = "tests/v3/storage/test_sqlite_source_age_gaps.py"
MUTATIONS = (
    (
        "drop_equal_closure",
        "custom_components/heima/v3/storage/prune_source_age_gaps.py",
        "closing is not None and closing <= floor",
        "closing is not None and closing < floor",
        "test_closed_gap_pruned_at_supported_floor_and_old_read_is_unknown",
    ),
    (
        "ignore_pruned_history_floor",
        "custom_components/heima/v3/storage/sqlite_source_age_gaps.py",
        "if parse_instant(self.request.start) < floor:",
        "if False:",
        "test_closed_gap_pruned_at_supported_floor_and_old_read_is_unknown",
    ),
    (
        "ignore_pending_boundaries",
        "custom_components/heima/v3/storage/prune_source_age_gaps.py",
        "if not self.pending_boundaries_acknowledged:",
        "if False:",
        "test_open_gap_and_pending_acknowledgement_block_pruning",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-source-gap-prune-mutants-") as directory:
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
                "Source gap prune baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, source_name, target, replacement, expected in MUTATIONS:
            source = work / source_name
            original = source.read_text()
            if original.count(target) != 1:
                raise SystemExit("Source gap prune mutation target changed: " + name)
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
                    "Source gap prune mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
