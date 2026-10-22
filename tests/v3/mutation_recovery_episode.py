"""Selected CA4-152 state/episode mutations against behavioral tests."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "erase_startup_episode",
        "        if power_evidence and episode_id is None:\n",
        '        if power_evidence and episode_id is None and self._state != "startup_recovery":\n',
    ),
    (
        "power_over_degraded",
        '        if state == "degraded_recovery" and episode_id is not None:\n',
        '        if False and state == "degraded_recovery" and episode_id is not None:\n',
    ),
    (
        "return_to_power_after_degraded",
        "            episode_announced = True\n        elif state not in",
        "            episode_announced = False\n        elif state not in",
    ),
    (
        "early_reconciliation",
        '            self._state != "normal"\n',
        '            self._state == "startup_recovery"\n',
    ),
    (
        "repeat_reconciliation",
        "        self._reconciliation_completed = True\n        return True\n",
        "        self._reconciliation_completed = False\n        return True\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-episode-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/recovery_episode.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_recovery_episode.py",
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
                "Recovery episode baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery episode mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery episode mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
