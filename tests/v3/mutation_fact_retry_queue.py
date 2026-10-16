"""Fact queue loss/version/worker lifetime semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "marker_value_equality",
        "fact_retry_queue.py",
        "if self._streams.get(marker.stream_ref) is marker:",
        "if self._streams.get(marker.stream_ref) == marker:",
        "test_same_instant_stream_loss_version_survives_older_marker_ack",
    ),
    (
        "admission_frozen",
        "fact_retry_queue.py",
        "@dataclass(frozen=True, slots=True)\nclass FactQueueAdmission:",
        "@dataclass(frozen=False, slots=True)\nclass FactQueueAdmission:",
        "test_admission_outcome_is_frozen_and_slotted",
    ),
    (
        "admission_slots",
        "fact_retry_queue.py",
        "@dataclass(frozen=True, slots=True)\nclass FactQueueAdmission:",
        "@dataclass(frozen=True, slots=False)\nclass FactQueueAdmission:",
        "test_admission_outcome_is_frozen_and_slotted",
    ),
    (
        "attempt_frozen",
        "fact_retry_queue.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass FactQueueAttempt:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass FactQueueAttempt:",
        "test_attempts_are_factory_only_frozen_slotted_and_foreign_or_duplicate_reject",
    ),
    (
        "attempt_slots",
        "fact_retry_queue.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass FactQueueAttempt:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass FactQueueAttempt:",
        "test_attempts_are_factory_only_frozen_slotted_and_foreign_or_duplicate_reject",
    ),
    (
        "old_ack_clears_grown_loss",
        "fact_retry_queue.py",
        "if self._streams.get(marker.stream_ref) is marker:",
        "if marker.stream_ref in self._streams:",
        "test_growing_stream_loss_is_not_cleared_by_older_ack",
    ),
    (
        "old_ack_cleans_new_global",
        "fact_retry_queue.py",
        "if attempt.global_loss is self._global:",
        "if True:",
        "test_new_global_version_cannot_be_cleaned_by_old_attempt_or_close_on_ack",
    ),
    (
        "ordinary_loss_advances_global",
        "fact_retry_queue.py",
        "global_loss=self._global,",
        "global_loss=None,",
        "test_new_global_version_cannot_be_cleaned_by_old_attempt_or_close_on_ack",
    ),
    (
        "value_equality_misses_same_time_loss",
        "fact_retry_queue.py",
        "if plan.global_loss is not self._global:",
        "if plan.global_loss != self._global:",
        "test_same_instant_additional_global_loss_is_dirty_even_if_value_equal",
    ),
    (
        "accept_foreign_attempt",
        "fact_retry_queue.py",
        "if attempt is not self._active:",
        "if False:",
        "test_marker_only_foreign_and_completed_attempts_are_rejected",
    ),
    (
        "lose_marker_reserve_on_ack",
        "fact_retry_queue.py",
        "GLOBAL_LOSS_RESERVE_BYTES + self._stream_bytes)",
        "GLOBAL_LOSS_RESERVE_BYTES)",
        "test_old_ack_keeps_grown_marker_reserve_for_next_admission",
    ),
    (
        "detached_bytes_zero",
        "pending_facts.py",
        "if item.candidate.order not in self._items",
        "if False",
        "test_overflow_during_write_keeps_pinned_bytes_and_never_resurrects_loss",
    ),
    (
        "stale_plan_allowed",
        "pending_facts.py",
        "self.require_snapshot(view)\n        self._validate_append(incoming)",
        "self._validate_append(incoming)",
        "test_internal_retention_rejects_invalid_plan_before_any_mutation",
    ),
    (
        "forget_discarded_highwater",
        "pending_facts.py",
        "self._last = (incoming.candidate.order, incoming.fact.when)\n        self._revision = object()\n        return tuple(removed)",
        "self._last = None\n        self._revision = object()\n        return tuple(removed)",
        "test_discarded_input_consumes_high_water_and_rejects_reuse",
    ),
    (
        "drop_later_work_on_ack",
        "pending_facts.py",
        "retained = self._items.pop(item.candidate.order, None)",
        "self._items.clear()\n            retained = None",
        "test_events_keep_multiplicity_and_attempt_ack_preserves_newer_facts",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-pending-facts-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/pending_facts.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_fact_retry_queue.py",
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
            source = work / "custom_components/heima/v3/runtime" / filename
            original = (root / "custom_components/heima/v3/runtime" / filename).read_text()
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
