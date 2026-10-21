"""Selected A3 durable stream-loss coverage mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/read_stream_queue_losses.py"
TEST = "tests/v3/storage/test_read_stream_queue_losses.py"
MUTATIONS = (
    (
        "trust_pending_loss",
        "trustworthy = self.pending_boundaries_acknowledged",
        "trustworthy = True",
        "test_stream_selection_pending_ack_and_endpoints",
    ),
    (
        "ignore_binding_mismatch",
        "if cursor.fetchone() != expected:",
        "if False and cursor.fetchone() != expected:",
        "test_durable_identity_or_interval_corruption_fails_closed",
    ),
    (
        "exclude_lost_instant",
        "HistoryInterval(loss.first_lost_at, loss.last_lost_at, True, True)",
        "HistoryInterval(loss.first_lost_at, loss.last_lost_at, False, True)",
        "test_stream_selection_pending_ack_and_endpoints",
    ),
    (
        "allow_unfenced_read",
        "if not connection.in_transaction:",
        "if False and not connection.in_transaction:",
        "test_read_requires_transaction",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-a3-stream-loss-mutants-") as directory:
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
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Stream-loss mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Stream-loss mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Stream-loss mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
