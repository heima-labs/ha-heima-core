"""Selected A4 runtime health mutations in an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "runtime/resource_health.py",
        "unbounded_cycle_history",
        "_SAMPLE_CAPACITY = 128",
        "_SAMPLE_CAPACITY = 256",
    ),
    (
        "runtime/resource_health.py",
        "ignore_cycle_cpu_delta",
        "                process_cpu_ns - start.process_cpu_ns,",
        "                0,",
    ),
    (
        "runtime/resource_health.py",
        "failed_probe_not_stale",
        "        self._probe_stale = True\n        self._last_probe_failure = reason",
        "        self._probe_stale = False\n        self._last_probe_failure = reason",
    ),
    (
        "adapters/ha/resource_probe.py",
        "use_largest_cpu_limit",
        "    effective_cpu = min(candidates) if candidates else None",
        "    effective_cpu = max(candidates) if candidates else None",
    ),
    (
        "adapters/ha/resource_probe.py",
        "ignore_parent_memory_limit",
        "        memory_limit = min(limits) if limits else None",
        "        memory_limit = max(limits) if limits else None",
    ),
    (
        "runtime/resource_health_publication.py",
        "ignore_probe_memory_limit",
        "        budget = retry_queue_budget(memory_limit)",
        "        budget = retry_queue_budget(None)",
    ),
    (
        "runtime/resource_health_publication.py",
        "omit_health_projection",
        "        self._project_health(snapshot)",
        "        pass",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-resource-health-mutations-") as directory:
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
            "tests/v3/runtime/test_resource_health.py",
            "tests/v3/adapters/ha/test_resource_probe.py",
            "tests/v3/runtime/test_resource_health_publication.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(work)}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit(
                "Resource health baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for filename, name, old, new in MUTATIONS:
            source = work / "custom_components/heima/v3" / filename
            original = source.read_text()
            if original.count(old) != 1:
                raise SystemExit("Resource health mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Resource health mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
