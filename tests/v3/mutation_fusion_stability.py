"""Selected Fusion dwell and grace mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_stale_deadline_callback",
        "    if callback_token is not None and not callback_matches(state, callback_token, generation_id):",
        "    if False:",
        "pending_cancels_on_return_or_unavailability",
    ),
    (
        "skip_unavailability_grace",
        "        if grace_window is not None and last_committed is not None and last_committed.how.available:",
        "        if False:",
        "unavailable_grace_retains_last",
    ),
    (
        "restart_dwell_on_each_cycle",
        "    if pending is not None and _same_value(raw.value, state.pending_value):",
        "    if False:",
        "property_repeat_does_not_extend_dwell",
    ),
    (
        "ignore_same_value_epistemic_change",
        "return last is None or fact_change_fingerprint(raw) != fact_change_fingerprint(last)",
        "return last is None",
        "same_value_epistemic_change_commits_without_new_dwell",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fusion_stability.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-fusion-stability-mutations-") as directory:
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
            "tests/v3/runtime/test_fusion_stability.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Fusion stability baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Fusion stability mutation target changed: " + name)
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
