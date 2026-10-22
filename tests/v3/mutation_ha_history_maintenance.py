"""Selected semantic mutants of background maintenance at the HA boundary."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/adapters/ha/startup.py")
TEST = "tests/v3/adapters/ha/test_ha_history_maintenance.py"
MUTATIONS = (
    (
        "count_empty_time_rows_as_mutation",
        "any(deleted for _, deleted in result.time.deleted_by_type)",
        "bool(result.time.deleted_by_type)",
        "ha_maintenance_runs_full_transaction_off_loop",
    ),
    (
        "abandon_cancelled_maintenance",
        "completion = await self._host.wait(attempt)\n            self._host.settle(attempt, completion, retained=completion.error is not None)\n            raise",
        "raise",
        "cancelled_ha_maintenance_settles_worker",
    ),
    (
        "drop_maintenance_retry",
        '"history_maintenance", maintain, write_pending=True, retry_failed=retry_failed',
        '"history_maintenance", maintain, write_pending=True, retry_failed=False',
        "ha_maintenance_refuses_nonmatching_durable_inventory",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-ha-maintenance-mutants-") as directory:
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
            raise SystemExit(
                "HA maintenance baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"HA maintenance mutation target changed: {name}")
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
