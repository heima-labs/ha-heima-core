"""Selected composed registry-consumer impact mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "omit_transitive_fusion",
        "impacted_source_keys=impacted_layer2_fact_sources(active, candidate),",
        "impacted_source_keys=frozenset(),",
    ),
    (
        "use_old_candidate_signatures",
        "        registry_producer_signatures(candidate),",
        "        registry_producer_signatures(active),",
    ),
    (
        "drop_active_contract_inventory",
        "        registry_producer_signatures(active),",
        "        registry_producer_signatures(candidate),",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/registry_fact_consumer_impact.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-registry-consumer-mutations-") as directory:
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
            "tests/v3/runtime/test_registry_fact_consumer_impact.py",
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
                "Registry impact baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Registry impact mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
