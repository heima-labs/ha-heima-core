"""Selected HA orderly-stop ordering and retry mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/adapters/ha/orderly_stop.py")
TEST = "tests/v3/adapters/ha/test_orderly_stop.py"
MUTATIONS = (
    (
        "skip_clock_quiescence",
        "await self._stop_clock_recurrence()",
        "pass  # mutant leaves standing recurrence",
        "test_orderly_stop_quiesces_before_freezing_and_writes_after_drain",
    ),
    (
        "skip_recovery_checkpoint_quiescence",
        "await self._stop_recovery_checkpoint_recurrence()",
        "pass  # mutant leaves the checkpoint cadence active",
        "test_orderly_stop_quiesces_before_freezing_and_writes_after_drain",
    ),
    (
        "skip_drain",
        "await self._drain_accepted()",
        "pass  # mutant skips drain port",
        "test_orderly_stop_quiesces_before_freezing_and_writes_after_drain",
    ),
    (
        "invent_complete_producer_inventory",
        "inventory_complete=proof.inventory_complete,",
        "inventory_complete=True,",
        "test_unavailable_producer_inventory_never_records_orderly_stop",
    ),
    (
        "forget_stop_retry",
        "self._stop_failed = True",
        "self._stop_failed = False",
        "test_failed_stop_retries_same_final_barrier",
    ),
    (
        "skip_durable_stop_before_marker",
        "if not self._stop_durable:",
        "if False:",
        "test_orderly_stop_quiesces_before_freezing_and_writes_after_drain",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-orderly-stop-mutants-") as directory:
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
            raise SystemExit("Orderly stop baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Orderly stop mutation target changed: {name}")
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
