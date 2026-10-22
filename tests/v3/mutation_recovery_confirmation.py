"""Selected confirmation lifecycle, deadline, SQL and durability mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "runtime/recovery_confirmation.py",
        "allow_exact_deadline_approval",
        '        if monotonic_ns >= old.deadline_ns:\n            state: RecoveryRequestState = "expired"\n',
        '        if monotonic_ns > old.deadline_ns:\n            state: RecoveryRequestState = "expired"\n',
    ),
    (
        "runtime/recovery_confirmation.py",
        "ignore_resident_recipient",
        "            resident_recipient_exists and monotonic_ns < old.deadline_ns - _DAY_NS + _ESCALATION_NS\n",
        "            False and monotonic_ns < old.deadline_ns - _DAY_NS + _ESCALATION_NS\n",
    ),
    (
        "storage/sqlite_recovery_confirmation.py",
        "accept_changed_request_replay",
        "            if existing == (request.state, encoded):\n",
        "            if existing[0] == request.state:\n",
    ),
    (
        "storage/recovery_confirmation_checkpoint_owner.py",
        "publish_after_failed_checkpoint",
        "        if completion.error is not None:\n            return outcome, None, None\n",
        "        if False:\n            return outcome, None, None\n",
    ),
    (
        "storage/recovery_checkpoint_owner.py",
        "skip_confirmation_partition_in_immediate_write",
        "                changed = confirmation(connection) or changed\n",
        "                changed = changed\n",
    ),
    (
        "storage/recovery_checkpoint_owner.py",
        "flush_target_on_immediate_write",
        "        self._pending = (when, self._current, self._committed_targets)\n",
        "        self._pending = (when, self._current, self._current_targets)\n",
    ),
    (
        "runtime/response_ingress.py",
        "accept_expired_response",
        "            and monotonic_ns >= active.monotonic_deadline_ns\n",
        "            and False\n",
    ),
    (
        "runtime/response_ingress.py",
        "accept_unknown_action",
        "        if action not in active.declaration.allowed_actions:\n",
        "        if False:\n",
    ),
    (
        "runtime/response_ingress.py",
        "accept_duplicate_report",
        "        if report_key in self._seen_reports:\n",
        "        if False:\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-confirmation-mutations-") as directory:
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
            "tests/v3/runtime/test_recovery_confirmation.py",
            "tests/v3/runtime/test_response_ingress.py",
            "tests/v3/storage/test_sqlite_recovery_confirmation.py",
            "tests/v3/storage/test_recovery_confirmation_checkpoint_owner.py",
            "tests/v3/storage/test_recovery_checkpoint_owner.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(work),
        }
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Recovery confirmation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for filename, name, old, new in MUTATIONS:
            source = work / "custom_components/heima/v3" / filename
            original = source.read_text()
            if original.count(old) != 1:
                raise SystemExit("Recovery confirmation mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery confirmation mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
