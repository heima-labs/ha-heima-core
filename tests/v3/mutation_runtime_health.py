"""CA4-109/110 immutable occurrences and outcome semantics supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "RuntimeHealthOccurrence_frozen",
        "contracts/runtime_health.py",
        "@dataclass(frozen=True, slots=True)\nclass RuntimeHealthOccurrence:",
        "@dataclass(frozen=False, slots=True)\nclass RuntimeHealthOccurrence:",
        "test_builder_canonicalizes_causes_without_mutating_input",
    ),
    (
        "RuntimeHealthOccurrence_slots",
        "contracts/runtime_health.py",
        "@dataclass(frozen=True, slots=True)\nclass RuntimeHealthOccurrence:",
        "@dataclass(frozen=True, slots=False)\nclass RuntimeHealthOccurrence:",
        "test_builder_canonicalizes_causes_without_mutating_input",
    ),
    (
        "DurableWriteOutcome_frozen",
        "runtime/persistence_health.py",
        "@dataclass(frozen=True, slots=True)\nclass DurableWriteOutcome:",
        "@dataclass(frozen=False, slots=True)\nclass DurableWriteOutcome:",
        "test_outcome_is_frozen_and_slotted",
    ),
    (
        "DurableWriteOutcome_slots",
        "runtime/persistence_health.py",
        "@dataclass(frozen=True, slots=True)\nclass DurableWriteOutcome:",
        "@dataclass(frozen=True, slots=False)\nclass DurableWriteOutcome:",
        "test_outcome_is_frozen_and_slotted",
    ),
    (
        "retry_returns_copy",
        "runtime/runtime_health.py",
        "return self._last",
        "from dataclasses import replace\n        return None if self._last is None else replace(self._last)",
        "test_transition_identity_scenario_and_stable_exact_retry",
    ),
    (
        "content_based_identity",
        "contracts/runtime_health.py",
        "canonical_json_bytes([run_id, transition_sequence])",
        "canonical_json_bytes([run_id, 1])",
        "test_transition_identity_scenario_and_stable_exact_retry",
    ),
    (
        "reverse_canonical_causes",
        "contracts/runtime_health.py",
        "tuple(sorted(set(causes)))",
        "tuple(sorted(set(causes), reverse=True))",
        "test_builder_canonicalizes_causes_without_mutating_input",
    ),
    (
        "clear_failure_on_any_success",
        "runtime/persistence_health.py",
        "self._retained_failed.discard(outcome.kind)\n            self._failure_without_commit = False",
        "self._retained_failed.clear()\n            self._failure_without_commit = False",
        "test_six_step_write_scenario_and_closed_writer_refusals",
    ),
    (
        "drop_work_clears_last_failure",
        "runtime/persistence_health.py",
        "self._retained_failed.discard(kind)\n\n    def _require_kind",
        "self._retained_failed.discard(kind)\n        self._failure_without_commit = False\n\n    def _require_kind",
        "test_discarding_failed_work_clears_only_retained_condition",
    ),
    (
        "empty_commit_clears_failure",
        "runtime/persistence_health.py",
        "if outcome is None:\n            return",
        "if outcome is None:\n            self._failure_without_commit = False\n            self._retained_failed.clear()\n            return",
        "test_six_step_write_scenario_and_closed_writer_refusals",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-pending-facts-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/runtime_health.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_runtime_health.py",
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
