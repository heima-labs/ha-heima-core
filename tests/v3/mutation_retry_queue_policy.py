"""Retry queue budget, accounting and priority semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "RetryQueueBudget_frozen",
        "@dataclass(frozen=True, slots=True)\nclass RetryQueueBudget:",
        "@dataclass(frozen=False, slots=True)\nclass RetryQueueBudget:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "RetryQueueBudget_slots",
        "@dataclass(frozen=True, slots=True)\nclass RetryQueueBudget:",
        "@dataclass(frozen=True, slots=False)\nclass RetryQueueBudget:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "RetryEvictionCandidate_frozen",
        "@dataclass(frozen=True, slots=True)\nclass RetryEvictionCandidate:",
        "@dataclass(frozen=False, slots=True)\nclass RetryEvictionCandidate:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "RetryEvictionCandidate_slots",
        "@dataclass(frozen=True, slots=True)\nclass RetryEvictionCandidate:",
        "@dataclass(frozen=True, slots=False)\nclass RetryEvictionCandidate:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "RetryEvictionPriority_frozen",
        "@dataclass(frozen=True, slots=True)\nclass RetryEvictionPriority:",
        "@dataclass(frozen=False, slots=True)\nclass RetryEvictionPriority:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "RetryEvictionPriority_slots",
        "@dataclass(frozen=True, slots=True)\nclass RetryEvictionPriority:",
        "@dataclass(frozen=True, slots=False)\nclass RetryEvictionPriority:",
        "test_records_are_frozen_and_slotted_and_plan_contains_only_order_references",
    ),
    (
        "floor_removed",
        "_QUEUE_FLOOR_BYTES = 32 * 1024 * 1024",
        "_QUEUE_FLOOR_BYTES = 0",
        "test_budget_decision_table_and_indivisible_byte_boundaries",
    ),
    (
        "share_doubled",
        "_MEMORY_SHARE_DENOMINATOR = 20",
        "_MEMORY_SHARE_DENOMINATOR = 10",
        "test_budget_decision_table_and_indivisible_byte_boundaries",
    ),
    (
        "scan_oldest_instead_of_latest",
        "for candidate in reversed(candidates):",
        "for candidate in candidates:",
        "test_priority_decision_table",
    ),
    ("forget_latest_key", "seen.add(candidate.state_key)", "pass", "test_priority_decision_table"),
    (
        "reverse_superseded_fifo",
        "tuple(reversed(superseded))",
        "tuple(superseded)",
        "test_priority_decision_table",
    ),
    (
        "boundaries_ordinary_events",
        "else:\n            protected.append(candidate.order)",
        "else:\n            events.append(candidate.order)",
        "test_priority_decision_table",
    ),
    (
        "collapse_repeated_events",
        "events.append(candidate.order)",
        "events[:] = events or [candidate.order]",
        "test_priority_decision_table",
    ),
    (
        "encode_only_fact_value",
        '{"fact": fact, "order": order}',
        '{"fact": fact.value, "order": order}',
        "test_canonical_queue_envelope_contains_full_fact_and_order_without_changing_fact",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-retry-policy-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/retry_queue_policy.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_retry_queue_policy.py",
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
                "Retry-policy mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Retry-policy mutation target changed: " + name)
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
                    "Retry-policy mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
        source.write_text(original)


if __name__ == "__main__":
    main()
