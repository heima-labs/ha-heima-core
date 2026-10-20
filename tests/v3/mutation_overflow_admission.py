"""Overflow priority, accounting and invalidation semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "OverflowEntry_frozen",
        "@dataclass(frozen=True, slots=True)\nclass OverflowEntry:",
        "@dataclass(frozen=False, slots=True)\nclass OverflowEntry:",
        "test_results_and_entries_are_frozen_slotted_and_have_no_payload_journal",
    ),
    (
        "OverflowEntry_slots",
        "@dataclass(frozen=True, slots=True)\nclass OverflowEntry:",
        "@dataclass(frozen=True, slots=False)\nclass OverflowEntry:",
        "test_results_and_entries_are_frozen_slotted_and_have_no_payload_journal",
    ),
    (
        "OverflowAdmissionPlan_frozen",
        "@dataclass(frozen=True, slots=True)\nclass OverflowAdmissionPlan:",
        "@dataclass(frozen=False, slots=True)\nclass OverflowAdmissionPlan:",
        "test_results_and_entries_are_frozen_slotted_and_have_no_payload_journal",
    ),
    (
        "OverflowAdmissionPlan_slots",
        "@dataclass(frozen=True, slots=True)\nclass OverflowAdmissionPlan:",
        "@dataclass(frozen=True, slots=False)\nclass OverflowAdmissionPlan:",
        "test_results_and_entries_are_frozen_slotted_and_have_no_payload_journal",
    ),
    (
        "swap_ordinary_tiers",
        "for tier in (superseded_states, events):",
        "for tier in (events, superseded_states):",
        "test_superseded_states_are_dropped_before_older_events_and_latest_remains",
    ),
    (
        "ignore_marker_cost_during_ordinary_selection",
        "while payload_bytes + losses.byte_size + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:\n            entry = next(candidates, None)",
        "while payload_bytes + GLOBAL_LOSS_RESERVE_BYTES > capacity_bytes:\n            entry = next(candidates, None)",
        "test_capacity_boundary_includes_existing_loss_and_reserve_once",
    ),
    (
        "ordinary_drop_without_loss",
        "losses.ordinary(entry)",
        "pass",
        "test_multiple_discarded_states_merge_one_stream_extent_without_extra_markers",
    ),
    (
        "ordinary_global_loss_advances_invalidation",
        "self.global_changed = True\n            return",
        "self.global_changed = True\n            self.invalidation, self.order = entry.when, entry.candidate.order\n            return",
        "test_global_epoch_ordinary_loss_extends_without_invalidating_again",
    ),
    (
        "boundary_loss_ignores_earlier_start",
        "losses.irreducible(entry.loss_start, entry.loss_through, incoming)",
        "losses.irreducible(entry.when, entry.loss_through, incoming)",
        "test_protected_latest_and_boundaries_drop_in_oldest_order_and_use_earlier_loss_start",
    ),
    (
        "global_marker_charged_twice",
        "return self.payload_bytes + self.stream_loss_bytes + GLOBAL_LOSS_RESERVE_BYTES",
        "return self.queued_bytes + GLOBAL_LOSS_RESERVE_BYTES",
        "test_marker_growth_can_require_global_without_dropping_a_latest_state",
    ),
    (
        "ignore_replaced_loss_markers",
        "for marker in self.original.values():",
        "for marker in ():",
        "test_global_replacement_preserves_old_stream_loss_start_and_keeps_remaining_boundaries",
    ),
    (
        "oversized_latest_state_treated_as_event",
        'if incoming.candidate.kind == "event":',
        'if incoming.candidate.kind in ("event", "state"):',
        "test_oversized_incoming_drops_immediately_without_evicting_fitting_older_work",
    ),
    (
        "keep_old_stream_markers_after_global_opening",
        "self.replace_streams = True",
        "self.replace_streams = False",
        "test_global_replacement_preserves_old_stream_loss_start_and_keeps_remaining_boundaries",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-overflow-admission-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/overflow_admission.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_overflow_admission.py",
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
                "Overflow mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Overflow mutation target changed: " + name)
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
                    "Overflow mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
        source.write_text(original)


if __name__ == "__main__":
    main()
