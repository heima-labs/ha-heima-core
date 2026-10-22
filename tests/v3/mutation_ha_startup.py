"""Targeted semantic mutants of the HA startup continuity boundary."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "omit_interruption_schema",
        "    prepare_process_interruption_schema(connection)",
        "    pass  # mutant omits the required process tables",
        "fresh_start_opens_one_durable_process_gap",
    ),
    (
        "forget_matched_opening",
        "        gate.settle(host, opening_attempt, opening_completion)",
        "        host.settle(opening_attempt, opening_completion, retained=False)",
        "fresh_start_opens_one_durable_process_gap",
    ),
    (
        "omit_cycle_fact_schema",
        "    prepare_cycle_batch_schema(connection)",
        "    pass  # mutant omits durable cycle tables",
        "fresh_start_opens_one_durable_process_gap",
    ),
    (
        "omit_queue_loss_schema",
        "    prepare_queue_loss_schema(connection)",
        "    pass  # mutant omits loss stream tables",
        "fresh_start_opens_one_durable_process_gap",
    ),
    (
        "omit_baseline_schema",
        "    prepare_baseline_validity_schema(connection)",
        "    pass  # mutant omits baseline references",
        "fresh_start_opens_one_durable_process_gap",
    ),
    (
        "omit_history_index",
        "    prepare_history_query_index(connection)",
        "    pass  # mutant omits the historical expression index",
        "startup_stages_complete_a3_history_schema",
    ),
    (
        "omit_source_age_schema",
        "    prepare_source_age_gap_schema(connection)",
        "    pass  # mutant omits source-age history metadata",
        "startup_stages_complete_a3_history_schema",
    ),
    (
        "omit_retention_marker_schema",
        "    prepare_retention_marker_schema(connection)",
        "    pass  # mutant omits pruning coverage metadata",
        "startup_stages_complete_a3_history_schema",
    ),
    (
        "omit_recovery_critical_read",
        "                    read_critical_checkpoint_entries(connection),",
        "                    None,",
        "recovery_bootstrap_reads_three_partitions",
    ),
    (
        "omit_recovery_target_read",
        "                    read_recovery_target_snapshots(connection),",
        "                    (),",
        "recovery_bootstrap_reads_three_partitions",
    ),
    (
        "omit_recovery_confirmation_read",
        "                    read_recovery_confirmation_requests(connection),",
        "                    (),",
        "recovery_bootstrap_reads_three_partitions",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/startup.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-ha-startup-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_startup.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("HA startup baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"HA startup mutation target changed: {name}")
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
