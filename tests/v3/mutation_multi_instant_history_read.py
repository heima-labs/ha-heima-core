"""Check durable history readers with equality-restoring mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "history_selection_equality",
        "custom_components/heima/v3/storage/history_record_selection.py",
        "decoded.fact.when > validate_instant(completed_at)",
        "decoded.fact.when != validate_instant(completed_at)",
        "tests/v3/storage/test_history_record_selection.py",
    ),
    (
        "retention_inventory_equality",
        "custom_components/heima/v3/storage/retained_fact_inventory.py",
        "decoded.fact.when > validate_instant(completed_at)",
        "decoded.fact.when != validate_instant(completed_at)",
        "tests/v3/storage/test_time_pruning.py",
    ),
    (
        "global_seed_equality",
        "custom_components/heima/v3/storage/read_global_queue_coverage.py",
        "when > validate_instant(fact_row[2])",
        "when != validate_instant(fact_row[2])",
        "tests/v3/storage/test_read_global_queue_coverage.py",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-history-instant-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        for name, module, target, replacement, test in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("History mutation target changed: " + name)
            command = [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "-c",
                "pytest-v3.ini",
                test,
                "--hypothesis-seed=3145",
                "-x",
                "-q",
            ]
            baseline = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            if baseline.returncode:
                raise SystemExit("History baseline failed:\n" + baseline.stdout + baseline.stderr)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
