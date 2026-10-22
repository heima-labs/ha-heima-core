"""Selected system clock-recurrence mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/adapters/ha/clock_recurrence.py")
TEST = "tests/v3/adapters/ha/test_clock_recurrence.py"
MUTATIONS = (
    (
        "change_sixty_second_interval",
        "IntervalRecurrence(Window(60))",
        "IntervalRecurrence(Window(61))",
        "test_periodic_correction_opens_gap_then_next_cycle_ends_it",
    ),
    (
        "omit_periodic_comparison",
        "comparison = self._clock.check_periodic()",
        "comparison = self._clock.next_cycle().comparison",
        "test_periodic_correction_opens_gap_then_next_cycle_ends_it",
    ),
    (
        "start_overlapping_worker",
        "if self._task is None or self._task.done():",
        "if True:",
        "test_overlapping_ticks_do_not_start_a_second_worker",
    ),
    (
        "drop_explicit_boundary_retry",
        "self._retry_failed = True",
        "self._retry_failed = False",
        "test_failed_boundary_retries_on_next_tick_without_false_receipt",
    ),
    (
        "fabricate_complete_inventory",
        "return ProducerAccountingState(False, None)",
        "return ProducerAccountingState(True, None)",
        "test_without_active_producer_inventory_empty_tick_never_certifies_history",
    ),
    (
        "ignore_pending_accounting",
        "inventory_complete=proof.inventory_complete,",
        "inventory_complete=True,",
        "test_without_active_producer_inventory_empty_tick_never_certifies_history",
    ),
    (
        "forget_watermark_retry",
        "self._watermark_failed = True",
        "self._watermark_failed = False",
        "test_failed_watermark_retries_original_instant_before_new_tick",
    ),
    (
        "skip_gap_drain_before_watermark",
        "attempt = self._gaps.dispatch(retry_failed=self._retry_failed)",
        "attempt = None  # mutant skips clock boundary work",
        "test_gap_boundary_is_committed_before_watermark_at_same_tick",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-clock-recurrence-mutants-") as directory:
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
                "Clock recurrence baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Clock recurrence mutation target changed: {name}")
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
