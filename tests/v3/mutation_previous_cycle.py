"""Selected semantic mutants of the previous-cycle state view."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/runtime/previous_cycle.py")
TEST = "tests/v3/runtime/test_previous_cycle.py"
MUTATIONS = (
    (
        "retain_impacted_predecessor",
        "if key in new_keys and key not in impacted",
        "if key in new_keys",
        "test_activation_requires_both_survival_and_no_impact",
    ),
    (
        "accept_future_fact",
        "if fact.when > completed_at:",
        "if False:",
        "test_invalid_final_inventory_never_replaces_snapshot",
    ),
    (
        "forget_final_state",
        "self._records = MappingProxyType(result)",
        "self._records = MappingProxyType({})",
        "test_initial_and_missing_previous_are_absent_not_unavailable",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-previous-cycle-mutants-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / SOURCE
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            TEST,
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
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Previous-cycle baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Previous-cycle mutation target changed: {name}")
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
