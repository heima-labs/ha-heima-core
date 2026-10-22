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
        "if latest is None or latest[:2] != (marker.cycle_id, marker.completed_at):",
        "if False:",
        "test_marker_write_rejects_unmatched_durable_boundary",
    ),
    (
        "hydrate_mismatched_marker",
        "if latest != (marker.cycle_id, marker.completed_at):\n        return None",
        "if False:\n        return None",
        "test_mismatched_stored_marker_is_consumed_without_hydration",
    ),
    (
        "trust_stale_previous_state",
        'or canonical_json_bytes(decoded["fact"]) != house_fact_canonical_bytes(fact)',
        "or False",
        "test_snapshot_rejects_old_value_when_later_durable_state_changed",
    ),
    (
        "forget_absent_previous_key",
        "rows.append((key.fact_type, where_json, encoded))",
        "if encoded is not None:\n                rows.append((key.fact_type, where_json, encoded))",
        "test_snapshot_keeps_exact_present_and_absent_previous_keys",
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
