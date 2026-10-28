"""Selected isolated single-snapshot Sun reader mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "read_twice",
        'state = self._states.get("sun.sun")',
        'state = self._states.get("sun.sun"); self._states.get("sun.sun")',
        "one_state_snapshot",
    ),
    (
        "drop_attributes",
        "attributes = dict(source_attributes)",
        "attributes = {}",
        "one_state_snapshot",
    ),
    (
        "forget_report_time",
        "            last_reported = state.last_reported\n        readings = tuple(",
        "            last_reported = None\n        readings = tuple(",
        "report_age_gate",
    ),
    ("accept_wrong_path", "or binding.attribute != attribute", "or False", "noncore_path"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/sensor_reader.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-sun-reader-") as directory:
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
            "tests/v3/adapters/ha/test_solar_pair_reader.py",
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
                "Sun pair mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Sun pair mutation target changed: " + name)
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
