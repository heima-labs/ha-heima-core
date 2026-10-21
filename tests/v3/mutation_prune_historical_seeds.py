"""Selected mutants for historical seed-reference pruning."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/prune_historical_seeds.py"
TEST = "tests/v3/storage/test_read_global_queue_coverage.py"
MUTATIONS = (
    (
        "exclude_equal_supported_floor",
        "if next_when <= floor:",
        "if next_when < floor:",
        "test_old_seed_reference_pruned_only_after_next_seed_exits_supported_window",
    ),
    (
        "omit_superseding_seed",
        "zip(seeds, seeds[1:])",
        "zip(seeds, ())",
        "test_old_seed_reference_pruned_only_after_next_seed_exits_supported_window",
    ),
    (
        "use_now_instead_of_supported_floor",
        "if next_when <= floor:",
        "if next_when <= self.now:",
        "test_old_seed_reference_pruned_only_after_next_seed_exits_supported_window",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-prune-seed-mutants-") as directory:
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
            raise SystemExit("Seed pruning baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Seed pruning mutation target changed: " + name)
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
                    "Seed pruning mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
