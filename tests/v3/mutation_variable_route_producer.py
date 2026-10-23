"""Selected variable-route producer generation mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_inactive_generation",
        "if self._generation is not expected or self._read_active() is not expected:",
        "if False:",
        "variable_port_fences_inactive_and_same_id_copy",
    ),
    (
        "skip_route_digest_validation",
        "            or len(route_fingerprint) != 64",
        "            or False",
        "variable_binding_and_route_digest_fail_closed",
    ),
    (
        "allow_duplicate_variable_producer",
        "        if key in producers or key in variable:",
        "        if False:",
        "variable_registration_rejects_fixed_route_wrong_kind_and_duplicate",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/state_producers.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-variable-route-mutations-") as directory:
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
            "tests/v3/runtime/test_variable_route_state_producer.py",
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
                "Variable route baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Variable route mutation target changed: " + name)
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
