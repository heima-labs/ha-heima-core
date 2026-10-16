"""Full-cycle seal, stale intake and immutable boundary semantic mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "CycleInputBarrier_frozen",
        "contracts/cycle_barrier.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleInputBarrier:",
        "@dataclass(frozen=False, slots=True)\nclass CycleInputBarrier:",
        "test_records_are_frozen_slotted_and_completion_is_factory_only",
    ),
    (
        "CycleInputBarrier_slots",
        "contracts/cycle_barrier.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleInputBarrier:",
        "@dataclass(frozen=True, slots=False)\nclass CycleInputBarrier:",
        "test_records_are_frozen_slotted_and_completion_is_factory_only",
    ),
    (
        "CompletedCycleBoundary_frozen",
        "runtime/state_acceptance.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass CompletedCycleBoundary:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass CompletedCycleBoundary:",
        "test_records_are_frozen_slotted_and_completion_is_factory_only",
    ),
    (
        "CompletedCycleBoundary_slots",
        "runtime/state_acceptance.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass CompletedCycleBoundary:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass CompletedCycleBoundary:",
        "test_records_are_frozen_slotted_and_completion_is_factory_only",
    ),
    (
        "intake_refreezes_after_late_append",
        "runtime/state_acceptance.py",
        "if self._input_barrier is None:\n                self._input_barrier = CycleInputBarrier",
        "if True:\n                self._input_barrier = CycleInputBarrier",
        "test_intake_stays_frozen_while_late_state_and_event_append_then_complete",
    ),
    (
        "seal_uses_intake_ordinal",
        "runtime/state_acceptance.py",
        'object.__setattr__(completed, "max_append_ordinal", self._ordinal)',
        'object.__setattr__(completed, "max_append_ordinal", self._input_barrier.max_append_ordinal)',
        "test_intake_stays_frozen_while_late_state_and_event_append_then_complete",
    ),
    (
        "complete_keeps_old_intake",
        "runtime/state_acceptance.py",
        "self._input_barrier = None\n            return completed",
        "pass\n            return completed",
        "test_successful_completion_resets_intake_for_next_cycle_without_changing_old_boundary",
    ),
    (
        "abort_keeps_old_intake",
        "runtime/state_acceptance.py",
        "self._require_open(cycle)\n            self._cycle = None\n            self._input_barrier = None",
        "self._require_open(cycle)\n            self._cycle = None",
        "test_abort_returns_no_completion_and_next_cycle_has_new_intake",
    ),
    (
        "skip_final_domain_validation",
        "runtime/state_acceptance.py",
        "CycleInputBarrier(cycle.cycle_id, cycle.when, self._ordinal)\n            completed =",
        "None\n            completed =",
        "test_unrepresentable_final_ordinal_does_not_close_or_certify_cycle",
    ),
    (
        "compose_ignores_missing_late_append",
        "storage/sqlite_cycle_batch.py",
        "if len(items) != final.max_append_ordinal:",
        "if False:",
        "test_composition_rejects_partial_or_mismatched_items_before_sql",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-pending-facts-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/storage/sqlite_cycle_batch.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_cycle_seal.py",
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
                "Pending-fact mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, filename, target, replacement, expected in MUTATIONS:
            source = work / "custom_components/heima/v3" / filename
            original = (root / "custom_components/heima/v3" / filename).read_text()
            if original.count(target) != 1:
                raise SystemExit("Pending-fact mutation target changed: " + name)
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
                    "Pending-fact mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)
        source.write_text(original)


if __name__ == "__main__":
    main()
