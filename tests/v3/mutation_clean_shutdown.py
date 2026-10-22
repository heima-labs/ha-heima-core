"""Selected clean-marker durability and single-use mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/storage/sqlite_clean_shutdown.py")
TEST = "tests/v3/storage/test_sqlite_clean_shutdown.py"
MUTATIONS = (
    (
        "reuse_clean_marker",
        'connection.execute("DELETE FROM clean_shutdown_markers_v1 WHERE slot = 1").close()',
        "pass  # mutant leaves marker available",
        "test_clean_marker_is_written_after_stop_and_consumed_with_startup_opening",
    ),
    (
        "skip_durable_stop_match",
        "if stop != (marker.run_id, self.stopped_at):",
        "if False:",
        "test_marker_write_rejects_unmatched_durable_boundary",
    ),
    (
        "allow_nonlatest_cycle",
        "if latest != (marker.cycle_id, marker.completed_at):",
        "if False:",
        "test_marker_write_rejects_unmatched_durable_boundary",
    ),
    (
        "hydrate_mismatched_marker",
        "return marker if latest == (marker.cycle_id, marker.completed_at) else None",
        "return marker",
        "test_mismatched_stored_marker_is_consumed_without_hydration",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-clean-marker-mutants-") as directory:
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
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Clean marker baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Clean marker mutation target changed: {name}")
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print(f"killed: {name}")
            source.write_text(original)


if __name__ == "__main__":
    main()
