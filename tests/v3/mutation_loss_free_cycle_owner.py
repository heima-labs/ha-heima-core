"""Targeted contract mutations of fact-only cycle persistence ownership."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_overflowed_cycle_boundary",
        "if not admission.retained or admission.discarded:",
        "if False:",
        "empty_cycle_marker_overflow_refuses_unaccounted_success",
    ),
    (
        "ignore_overflow",
        "        if admission.discarded:",
        "        if False:",
        "overflow_blocks_fact_only_commit",
    ),
    (
        "omit_existing_loss_guard",
        "        if self._queue.stream_losses or self._queue.global_loss is not None:",
        "        if False:",
        "existing_global_loss_marker",
    ),
    (
        "ack_without_queue_receipt",
        "            self._queue.acknowledge(queue_attempt)",
        "            pass",
        "completed_cycle_writes_exact_fact_prefix",
    ),
    (
        "omit_independent_obligation_at_seal",
        "        self._require_only_owned_obligations()\n        if self._queue.stream_losses",
        "        if self._queue.stream_losses",
        "independent_audit_cannot_be_omitted",
    ),
    (
        "omit_independent_obligation_at_dispatch",
        "        self._require_only_owned_obligations()\n        assert self._boundary is not None",
        "        assert self._boundary is not None",
        "independent_audit_after_seal",
    ),
    (
        "omit_cycle_marker_accounting",
        '        self._resolutions.append(AccountingResolution(marker_item, "written"))',
        "        pass",
        "empty_completed_cycle_commits_one_marker",
    ),
    (
        "omit_late_stream_loss_guard_for_empty_cycle",
        "if queue_attempt.stream_losses or queue_attempt.global_loss is not None:",
        "if False or queue_attempt.global_loss is not None:",
        "empty_cycle_rejects_stream_loss",
    ),
    (
        "omit_late_global_loss_guard_for_empty_cycle",
        "if queue_attempt.stream_losses or queue_attempt.global_loss is not None:",
        "if queue_attempt.stream_losses or False:",
        "empty_cycle_rejects_loss",
    ),
    (
        "accept_state_as_prepared_event",
        '            if prepared.candidate.kind != "event":',
        "            if False:",
        "state_fact_cannot_enter_prepared_event_path",
    ),
    (
        "drop_prepared_event_before_accounting",
        '                raise ValueError("Cycle event admission requires event semantics")\n            self._admit_prepared(prepared)',
        '                raise ValueError("Cycle event admission requires event semantics")\n            pass',
        "prepared_events_join_state_cycle",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/loss_free_cycle_owner.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-loss-free-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_loss_free_cycle_owner.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Loss-free cycle baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Loss-free cycle mutation target changed: {name}")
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
