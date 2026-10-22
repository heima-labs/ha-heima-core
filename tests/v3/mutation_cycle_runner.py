"""Selected semantic mutants of the Layer-0/1 cycle lease."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/runtime/cycle_runner.py")
TEST = "tests/v3/runtime/test_cycle_runner.py"
MUTATIONS = (
    (
        "omit_clock_gap_handoff",
        "self._finish_clock_gaps(tick)",
        "pass  # mutant drops clock-gap completion",
        "test_clock_correction_intent_uses_same_cycle_clock_without_durable_claim",
    ),
    (
        "ignore_previous_generation_swap",
        "if self._previous.snapshot().records is not lease.previous.records:",
        "if False:",
        "test_previous_declarations_cannot_change_mid_cycle",
    ),
    (
        "omit_previous_cycle_seal",
        "self._previous.seal(lease.state.cycle_id, lease.tick.when, final_facts)",
        "pass  # mutant omits successful-cycle previous view",
        "test_successful_cycle_seals_only_final_state_after_intake_barrier",
    ),
    (
        "leave_aborted_allocator_open",
        "self._states.end_cycle(lease.state)",
        "pass  # mutant leaves state cycle open",
        "test_missing_final_or_barrier_cannot_complete_and_abort_keeps_old_snapshot",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-cycle-runner-mutants-") as directory:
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
            raise SystemExit("Cycle runner baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Cycle runner mutation target changed: {name}")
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
