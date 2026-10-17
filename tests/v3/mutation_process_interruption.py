"""Targeted semantic mutants for durable startup interruption opening."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "forget_watermark",
        "sqlite_process_interruption.py",
        "start_at = None if watermark is None else watermark[0]",
        "start_at = None",
        "hard_crash_opening_uses",
    ),
    (
        "duplicate_open_on_restart",
        "sqlite_process_interruption.py",
        "if open_rows:",
        "if False:",
        "hard_crash_opening_uses",
    ),
    (
        "accept_failed_commit",
        "startup_interruption_gate.py",
        "if completion.error is None:\n            if type(completion.value) is not ProcessInterruptionOpening:",
        "if True:\n            if type(completion.value) is not ProcessInterruptionOpening:",
        "gate_waits_for_matched_commit",
    ),
    (
        "forget_durable_gate_result",
        "startup_interruption_gate.py",
        "self._opening = completion.value",
        "pass  # result forgotten",
        "gate_waits_for_matched_commit",
    ),
    (
        "close_without_receipt_match",
        "sqlite_process_interruption.py",
        "or receipt != identity",
        "or False",
        "closure_is_durable_exact_replay",
    ),
    (
        "close_before_intake_boundary",
        "sqlite_process_interruption.py",
        "opening.start_at is not None and intake.barrier.when <= opening.start_at",
        "False",
        "closure_requires_intake_after_known_opening",
    ),
    (
        "publish_uncommitted_closure",
        "startup_interruption_gate.py",
        "self._closure = completion.value",
        "pass  # closure forgotten",
        "closure_gate_waits_for_commit",
    ),
    (
        "ignore_prior_restarts",
        "process_interruption_history.py",
        "if interruption_id == self.opening.interruption_id:",
        "if True:",
        "history_read_keeps_gaps_from_prior_restarts",
    ),
    (
        "trust_uncertain_current_close",
        "process_interruption_history.py",
        "return combine_observation_coverage(self.current_coverage, (prior,))",
        "return prior",
        "closure_gate_waits_for_commit",
    ),
    (
        "ignore_foreign_open_gap",
        "process_interruption_history.py",
        "                    trustworthy = False\n                    continue\n                if closed_at is None",
        "                    continue\n                if closed_at is None",
        "history_read_rejects_stale_gate",
    ),
    (
        "skip_malformed_out_of_range",
        "process_interruption_history.py",
        "FROM process_interruptions_v1\n               ORDER BY interruption_id",
        "FROM process_interruptions_v1\n               WHERE start_at IS NULL OR start_at < '2027'\n               ORDER BY interruption_id",
        "history_read_does_not_skip_malformed",
    ),
    (
        "ignore_orderly_stop",
        "sqlite_process_interruption.py",
        "if start_at is None or stop[0] >= start_at:",
        "if False:",
        "orderly_stop_is_consumed_atomically",
    ),
    (
        "reuse_consumed_stop",
        "sqlite_process_interruption.py",
        'connection.execute(\n                "DELETE FROM orderly_observation_stops_v1 WHERE slot = 1"\n            ).close()',
        "pass  # stop was not consumed",
        "orderly_stop_is_consumed_atomically",
    ),
    (
        "prefer_stale_stop",
        "sqlite_process_interruption.py",
        "if start_at is None or stop[0] >= start_at:",
        "if True:",
        "stale_stop_cannot_override",
    ),
    (
        "write_stop_over_open_gap",
        "sqlite_process_interruption.py",
        'raise ValueError("Orderly stop cannot replace an open interruption")',
        "pass  # open gap ignored",
        "orderly_stop_rejects_open_gap",
    ),
    (
        "drain_before_durable_closure",
        "startup_interruption_gate.py",
        'if self._closure is None:\n            raise RuntimeError("Orderly drain requires durable interruption closure")',
        "if False:\n            pass",
        "gate_orders_open_close_drain_and_stop",
    ),
    (
        "drain_timestamp_precedes_closure",
        "startup_interruption_gate.py",
        "if observed_at < self._closure.closed_at:",
        "if False:",
        "gate_orders_open_close_drain_and_stop",
    ),
    (
        "read_during_orderly_drain",
        "startup_interruption_gate.py",
        'if self._drain_inventory is not None:\n            raise RuntimeError("Historical reads are closed during orderly drain")',
        "if False:\n            pass",
        "gate_orders_open_close_drain_and_stop",
    ),
    (
        "forget_durable_stop",
        "startup_interruption_gate.py",
        "self._stop = completion.value",
        "pass  # stop result forgotten",
        "gate_stop_reconciles_lost_commit_ack",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(
        prefix="heima-process-gap-mutations-"
    ) as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(
                root / name, work / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_sqlite_process_interruption.py",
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
            command,
            check=False,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Process-gap baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, filename, target, replacement, expected in MUTATIONS:
            relative = Path("custom_components/heima/v3/storage") / filename
            source = work / relative
            original = (root / relative).read_text()
            if original.count(target) != 1:
                raise SystemExit("Process-gap mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                check=False,
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Process-gap mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
