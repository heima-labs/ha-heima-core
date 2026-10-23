"""Selected Fusion producer and dependency mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_duplicate_output",
        "        if output in output_by_key:",
        "        if False:",
        "duplicate_output_id_missing_input_and_cycles",
    ),
    (
        "accept_dependency_cycle",
        "    if len(order) != len(by_id):",
        "    if False:",
        "duplicate_output_id_missing_input_and_cycles",
    ),
    (
        "skip_source_coverage",
        "            if not _covered_rooms(ref.where, rooms, zones) <= destination:",
        "            if False:",
        "strategy_arity_weight_and_location",
    ),
    (
        "accept_unknown_fact_ref",
        "            if key not in output_by_key:",
        "            if False:",
        "duplicate_output_id_missing_input_and_cycles",
    ),
    (
        "omit_upstream_stability",
        "            total = largest + _own_delay(rule, to_true=to_true)",
        "            total = _own_delay(rule, to_true=to_true)",
        "stability_paths_sum",
    ),
    (
        "nondeterministic_tied_path",
        "            parent = min(path for delay, path in upstream if delay == largest)",
        "            parent = max(path for delay, path in upstream if delay == largest)",
        "symmetric_window_adds",
    ),
    (
        "ignore_formula_available_floor",
        "            if registered.min_inputs > len(rule.inputs):",
        "            if False:",
        "formula_registration_and_compilation_fail_closed",
    ),
    (
        "accept_unpermitted_previous_position",
        "            if binding.permitted_previous_positions != actual_previous:",
        "            if False:",
        "formula_previous_cycle_requires_exact_authorized_self_memory",
    ),
    (
        "skip_formula_destination_rule",
        "        if rule.where != rule.inputs[0].where:",
        "        if False:",
        "formula_destination_rule_is_core_declared",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fusion_staging.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-fusion-mutations-") as directory:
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
            "tests/v3/runtime/test_fusion_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Fusion baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Fusion mutation target changed: " + name)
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
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
