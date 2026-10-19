"""The mutation evidence gate rejects infrastructure failures."""

import subprocess

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from mutation_result import require_behavioral_kill


@pytest.mark.parametrize(
    ("returncode", "stdout", "accepted"),
    [
        (1, "FAILED tests/v3/test_example.py::test_case\n1 failed, 3 passed in 0.12s", True),
        (0, "4 passed in 0.12s", False),
        (1, "1 failed in 0.12s", False),
        (1, "FAILED tests/v3/test_example.py::test_case\n0 passed in 0.12s", False),
        (1, "1 error in 0.12s", False),
        (1, "FAILED tests/v3/test_example.py::test_case\n1 failed, 1 error in 0.12s", False),
        (2, "FAILED tests/v3/test_example.py::test_case\n1 failed in 0.12s", False),
        (5, "no tests ran in 0.12s", False),
    ],
)
def test_only_a_pytest_test_failure_counts_as_kill(returncode, stdout, accepted):
    result = subprocess.CompletedProcess(("pytest",), returncode, stdout, "")
    if accepted:
        require_behavioral_kill(result, "example")
    else:
        with pytest.raises(SystemExit, match="no verified test failure"):
            require_behavioral_kill(result, "example")


@given(st.integers(min_value=0, max_value=100), st.integers(min_value=0, max_value=100))
@settings(max_examples=30, derandomize=True)
def test_passing_count_does_not_change_a_kill_but_any_error_rejects(passed, errors):
    summary = f"FAILED tests/v3/test_example.py::test_case\n1 failed, {passed} passed"
    require_behavioral_kill(subprocess.CompletedProcess(("pytest",), 1, summary, ""), "one")
    if errors:
        mixed = summary + f", {errors} errors"
        with pytest.raises(SystemExit, match="no verified test failure"):
            require_behavioral_kill(subprocess.CompletedProcess(("pytest",), 1, mixed, ""), "one")
