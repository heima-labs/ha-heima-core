"""Accept a targeted mutant kill only when pytest reports a failed test."""

import re
import subprocess


def require_behavioral_kill(result: subprocess.CompletedProcess[str], name: str) -> None:
    output = result.stdout + result.stderr
    failed_tests = re.search(r"\b[1-9][0-9]* failed\b", result.stdout)
    failed_node = re.search(r"(?m)^FAILED \S", result.stdout)
    collection_errors = re.search(r"\b[1-9][0-9]* errors?\b", result.stdout)
    if (
        result.returncode != 1
        or failed_tests is None
        or failed_node is None
        or collection_errors is not None
    ):
        raise SystemExit(
            f"Mutant {name} has no verified test failure (pytest exit {result.returncode}):\n"
            + output[-4000:]
        )
