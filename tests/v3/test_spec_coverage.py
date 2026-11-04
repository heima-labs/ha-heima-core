"""CA4-185: scenario coverage is computed from test markers, never written by hand."""

import pytest

from scripts import check_v3_specs as checker

_REVIEW = """# CA4-900 — sample

## Scenario review

| ID | Scenario | Result |
|---|---|---|
| S1 | First | ok |
| S2 | Second | ok |
| S3 | Third, withdrawn later | `withdrawn` |
| S4 | Fourth | ok |
"""


def _tree(tmp_path, review=_REVIEW, tests=""):
    reviews = tmp_path / "docs/specs/v3/reviews"
    reviews.mkdir(parents=True)
    (reviews / "CA4-900.md").write_text(review)
    (reviews / "CA4-901.md").write_text("# legacy\n\n| Scenario | Result |\n|---|---|\n| a | b |\n")
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    (test_dir / "test_sample.py").write_text(tests)
    return tmp_path, test_dir


def _run(tmp_path, issues, tests, capsys):
    root, test_dir = _tree(tmp_path, tests=tests)
    status = checker.coverage(issues, root, test_dir)
    return status, capsys.readouterr().out


@pytest.mark.spec("CA4-185/S1")
def test_uncovered_scenarios_are_listed(tmp_path, capsys):
    tests = (
        "import pytest\n"
        '@pytest.mark.spec("CA4-900/S1")\ndef test_a(): pass\n'
        '@pytest.mark.spec(\n    "CA4-900/S4",\n)\ndef test_b(): pass\n'
    )
    status, out = _run(tmp_path, ["CA4-900"], tests, capsys)
    assert (status, out) == (1, "CA4-900: 3 scenarios, uncovered: S2\n")


@pytest.mark.spec("CA4-185/S1")
def test_full_coverage_passes(tmp_path, capsys):
    tests = 'import pytest\n@pytest.mark.spec("CA4-900/S1", "CA4-900/S2", "CA4-900/S4")\ndef t(): pass\n'
    assert _run(tmp_path, ["CA4-900"], tests, capsys) == (
        0,
        "CA4-900: 3 scenarios, uncovered: none\n",
    )


@pytest.mark.spec("CA4-185/S2")
@pytest.mark.parametrize("citation", ["CA4-900/S9", "CA4-999/S1", "CA4-901/S1", "S1", "ca4-900/S1"])
def test_unknown_citation_fails_and_names_the_test(tmp_path, capsys, citation):
    tests = f'import pytest\n\n@pytest.mark.spec("{citation}")\ndef t(): pass\n'
    status, out = _run(tmp_path, [], tests, capsys)
    assert status == 1
    assert out.startswith(f"ERROR: unknown scenario {citation} at ")
    assert out.rstrip().endswith("test_sample.py:3")


@pytest.mark.spec("CA4-185/S2")
def test_non_string_citation_fails(tmp_path, capsys):
    status, out = _run(tmp_path, [], "import pytest\n@pytest.mark.spec(7)\ndef t(): pass\n", capsys)
    assert status == 1 and "unknown scenario 7" in out


@pytest.mark.spec("CA4-185/S3")
def test_withdrawn_scenario_stays_citable_and_is_not_required(tmp_path, capsys):
    tests = 'import pytest\n@pytest.mark.spec("CA4-900/S3", "CA4-900/S1", "CA4-900/S2", "CA4-900/S4")\ndef t(): pass\n'
    assert _run(tmp_path, ["CA4-900"], tests, capsys) == (
        0,
        "CA4-900: 3 scenarios, uncovered: none\n",
    )


@pytest.mark.spec("CA4-185/S4")
def test_live_lab_tests_count(tmp_path, capsys):
    root, test_dir = _tree(tmp_path)
    live = test_dir / "live_ha"
    live.mkdir()
    (live / "lab_case.py").write_text(
        'import pytest\n@pytest.mark.spec("CA4-900/S1", "CA4-900/S2", "CA4-900/S4")\ndef t(): pass\n'
    )
    assert checker.coverage(["CA4-900"], root, test_dir) == 0
    capsys.readouterr()


@pytest.mark.spec("CA4-185/S6")
def test_issue_without_id_column_is_reported_only_when_requested(tmp_path, capsys):
    assert _run(tmp_path, [], "", capsys) == (0, "")
    status, out = _run(tmp_path / "again", ["CA4-901"], "", capsys)
    assert (status, out) == (1, "ERROR: CA4-901 has no review with an ID scenario column\n")


def test_scenario_order_is_numeric(tmp_path, capsys):
    rows = "".join(f"| S{index} | x | ok |\n" for index in (1, 2, 10))
    root, test_dir = _tree(tmp_path, review="| ID | Scenario | Result |\n|---|---|---|\n" + rows)
    checker.coverage(["CA4-900"], root, test_dir)
    assert capsys.readouterr().out == "CA4-900: 3 scenarios, uncovered: S1, S2, S10\n"
