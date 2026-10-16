"""Bounded pending fact and writer-prefix semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "PreparedPendingFact_frozen",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PreparedPendingFact:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass PreparedPendingFact:",
        "test_records_are_factory_only_frozen_and_slotted",
    ),
    (
        "PreparedPendingFact_slots",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PreparedPendingFact:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass PreparedPendingFact:",
        "test_records_are_factory_only_frozen_and_slotted",
    ),
    (
        "PendingFactLease_frozen",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PendingFactLease:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass PendingFactLease:",
        "test_records_are_factory_only_frozen_and_slotted",
    ),
    (
        "PendingFactLease_slots",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PendingFactLease:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass PendingFactLease:",
        "test_records_are_factory_only_frozen_and_slotted",
    ),
    (
        "value_equality_for_lease_identity",
        "if lease is not self._active:",
        "if lease != self._active:",
        "test_failure_keeps_ordered_facts_and_new_attempt_rejects_old_equal_lease",
    ),
    (
        "ack_clears_later_items",
        "retained = self._items.pop(item.candidate.order, None)",
        "self._items.clear()\n            retained = None",
        "test_ack_prefix_keeps_later_pending_and_new_appends_counted_while_writer_runs",
    ),
    (
        "retry_discards_pending",
        "self._require_lease(lease)\n        self._active = None\n        self._revision = object()\n\n    def acknowledge",
        "self._require_lease(lease)\n        self._items.clear()\n        self._bytes = 0\n        self._active = None\n        self._revision = object()\n\n    def acknowledge",
        "test_failure_keeps_ordered_facts_and_new_attempt_rejects_old_equal_lease",
    ),
    (
        "ignore_metadata_reserve",
        "self._bytes + self._reserve + item.byte_size",
        "self._bytes + item.byte_size",
        "test_capacity_boundary_counts_canonical_bytes_and_reserved_metadata",
    ),
    (
        "uncount_inflight_bytes",
        "self._active = lease\n        self._revision = object()\n        return lease",
        "self._active = lease\n        self._bytes -= size\n        self._revision = object()\n        return lease",
        "test_every_transition_and_repeated_event_is_preserved_in_one_instant",
    ),
    (
        "forget_retired_high_water",
        "self._bytes -= retained.byte_size\n        self._active = None\n        self._revision = object()",
        "self._bytes -= retained.byte_size\n        self._last = None\n        self._active = None\n        self._revision = object()",
        "test_ack_retains_only_high_water_metadata_and_rejects_old_order_after_empty",
    ),
    (
        "ack_wrong_byte_total",
        "self._bytes -= retained.byte_size",
        "self._bytes = 0",
        "test_ack_prefix_keeps_later_pending_and_new_appends_counted_while_writer_runs",
    ),
    (
        "capacity_failure_consumes_order",
        "return False",
        "self._last = (order, item.fact.when)\n            return False",
        "test_oversized_input_leaves_no_retained_item_or_consumed_order",
    ),
    (
        "budget_update_evicts_pending",
        "self._capacity = capacity_bytes\n        self._revision = object()\n\n    def _validate_append",
        "self._capacity = capacity_bytes\n        self._items.clear()\n        self._bytes = 0\n        self._revision = object()\n\n    def _validate_append",
        "test_new_budget_does_not_retroactively_drop_or_acknowledge_anything",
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
            "tests/v3/runtime/test_pending_facts.py",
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
        for name, target, replacement, expected in MUTATIONS:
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


if __name__ == "__main__":
    main()
