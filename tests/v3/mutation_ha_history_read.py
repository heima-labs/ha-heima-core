"""Selected contract mutants for the HA historical read boundary."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/adapters/ha/startup.py")
TEST = "tests/v3/storage/test_read_historical_result.py"
MUTATIONS = (
    (
        "trust_caller_process_proof",
        "process=self._gate.history_read(\n                prepared.request, metadata_trustworthy=process_metadata_trustworthy\n            ),",
        "process=prepared.process,",
        "ha_read_uses_its_own_open_process_gap",
    ),
    (
        "abandon_cancelled_worker",
        "completion = await self._host.wait(attempt)\n            self._host.settle(attempt, completion, retained=False)\n            raise",
        "raise",
        "cancelled_ha_read_settles_worker_before_reuse",
    ),
    (
        "drop_explicit_retry",
        "retry_failed=retry_failed,",
        "retry_failed=False,",
        "failed_ha_read_settles_worker_and_reports_cause",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-ha-history-mutants-") as directory:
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
            raise SystemExit("HA history baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"HA history mutation target changed: {name}")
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
