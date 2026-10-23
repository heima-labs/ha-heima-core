"""Selected Fusion AtJob adapter mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "arm_wall_clock_instead_of_elapsed",
        'return AtJob(fusion_id, _OWNER, due, deadline.kind, "elapsed")',
        'return AtJob(fusion_id, _OWNER, due, deadline.kind, "wall_clock")',
        "planner_uses_elapsed_due",
    ),
    (
        "skip_superseded_deadline_cancel",
        "        scheduler.cancel(_OWNER, fusion_id)",
        "        pass",
        "adapter_replaces_arm_and_passes_captured_token_to_owner or cancel_without_replacement",
    ),
    (
        "drop_owner_callback",
        "scheduler.register(job, clock, lambda _job: callback(arm))",
        "scheduler.register(job, clock, lambda _job: None)",
        "adapter_replaces_arm_and_passes_captured_token_to_owner",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fusion_deadline_jobs.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-fusion-deadline-mutations-") as directory:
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
            "tests/v3/runtime/test_fusion_deadline_jobs.py",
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
                "Fusion deadline baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Fusion deadline mutation target changed: " + name)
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
