"""Selected A4 bootstrap composition mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "skip_target_filter",
        "    targets.retain_compatible(dict(handoff.active_channels))",
        "    pass  # mutant retains stale target semantics",
    ),
    (
        "skip_prior_request_trace",
        "    confirmation.load_pre_restart(snapshot.confirmations)",
        "    pass  # mutant loses prior open requests",
    ),
    (
        "always_rewrite_matching_checkpoint",
        "        committed=entries if matched is not None else None,",
        "        committed=None,",
    ),
    (
        "trust_stale_critical_generation",
        "    matched = stored.for_observation_set(observation_set) if stored is not None else None",
        "    matched = stored.entities if stored is not None else None",
    ),
    (
        "skip_pending_invalidation_retry",
        "            pending = self.confirmation.retry_pending()",
        "            pending = None",
    ),
    (
        "stop_after_one_prior_request",
        "            completed.append(occurrence)",
        "            completed.append(occurrence)\n            return tuple(completed)",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-bootstrap-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_recovery_bootstrap.py",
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
                "Recovery bootstrap baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / "custom_components/heima/v3/adapters/ha/recovery_bootstrap.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery bootstrap mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery bootstrap mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
