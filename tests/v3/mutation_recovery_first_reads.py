"""Selected first-read fence and comparison mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    ("rewrite_first_read", "        if member in self._seen:\n", "        if False:\n"),
    ("ignore_unavailable", "        if not available:\n", "        if False:\n"),
    ("invert_comparison", "        if current != baseline:\n", "        if current == baseline:\n"),
    (
        "ignore_silent_baselined_member",
        "        return frozenset(self._affected | (self._baselines.keys() - self._seen))\n",
        "        return frozenset(self._affected)\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-first-read-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/recovery_first_reads.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_recovery_first_reads.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "First-read mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("First-read mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "First-read mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
