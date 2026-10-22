"""Target checkpoint omission, replacement and envelope bounds."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "skip_stale_baseline_removal",
        '        connection.execute("DELETE FROM recovery_checkpoint_entities_v2").close()\n',
        "",
    ),
    (
        "disable_envelope_bound",
        "if len(encoded) > MAX_PAYLOAD_BYTES:",
        "if len(encoded) < 0:",
    ),
    (
        "accept_wrong_identity",
        '        if data["member"] != {"member_key": member_key, "kind": member_kind}:\n',
        '        if data["member"] == {"member_key": member_key, "kind": member_kind}:\n',
    ),
    (
        "ignore_observation_fingerprint",
        "            or self.observation_set_fingerprint != observation_set.fingerprint\n",
        "",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-checkpoint-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/storage/sqlite_recovery_checkpoint.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_sqlite_recovery_checkpoint.py",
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
                "Checkpoint mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Checkpoint mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Checkpoint mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
