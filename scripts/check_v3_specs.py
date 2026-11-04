#!/usr/bin/env python3
"""Check V3 spec navigation and review evidence; does not prove semantics."""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs/specs/v3/contract_registry.json"
HEADING = re.compile(r"^#{1,6} (.+)$", re.MULTILINE)
LOCAL_LINK = re.compile(r"\[[^]]+\]\(([^)]+)\)")
ISSUE = re.compile(
    r"^#### (CA4-\d+)\b[^\n]*\n(?P<body>.*?)(?=^#### CA4-\d+\b|\Z)", re.MULTILINE | re.DOTALL
)
STATUS = re.compile(r"\*\*Status:\*\*\s*([A-Z_]+)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issue", help="show the mapped contract dependency closure")
    parser.add_argument(
        "--open", action="store_true", help="list open CA4 issues from live backlog statuses"
    )
    parser.add_argument(
        "--coverage", nargs="+", metavar="CA4-N", help="list scenarios no test cites (CA4-185)"
    )
    parser.add_argument(
        "--spec-root", type=Path, default=ROOT, help="tree holding docs/specs/v3/reviews"
    )
    parser.add_argument(
        "--tests", type=Path, default=ROOT / "tests/v3", help="test tree scanned for spec markers"
    )
    args = parser.parse_args()
    if args.coverage:
        return coverage(args.coverage, args.spec_root, args.tests)
    errors: list[str] = []
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        errors.append("unsupported registry schema_version")

    def read_file(relative: str) -> str:
        path = ROOT / relative
        if path.is_absolute() and path.resolve().is_relative_to(ROOT) and path.is_file():
            return path.read_text(encoding="utf-8")
        errors.append(f"missing or invalid repository path: {relative}")
        return ""

    def check_local_links(relative: str) -> None:
        for target in LOCAL_LINK.findall(read_file(relative)):
            if "://" in target or target.startswith("#"):
                continue
            destination = (ROOT / relative).parent / target.split("#", 1)[0]
            if not destination.is_file():
                errors.append(f"broken local link in {relative}: {target}")

    check_local_links("docs/specs/v3/spec_workflow.md")

    categories = ("authoritative_layers", "orientation_only", "historical_only")
    listed = {category: set(data.get(category, [])) for category in categories}
    for category, paths in listed.items():
        for path in sorted(paths):
            read_file(path)
        if len(paths) != len(data.get(category, [])):
            errors.append(f"duplicate file in {category}")
    for first in categories:
        for second in categories:
            if first < second and listed[first] & listed[second]:
                errors.append(f"file has conflicting authority: {listed[first] & listed[second]}")

    constraint_ids: set[str] = set()
    for constraint in data.get("design_constraints", []):
        identifier = constraint["id"]
        if identifier in constraint_ids:
            errors.append(f"duplicate design constraint: {identifier}")
        constraint_ids.add(identifier)
        if constraint["text"] not in read_file(constraint["source"]):
            errors.append(f"design constraint source drift: {identifier}")

    contracts = data.get("contracts", [])
    contract_ids = [contract["id"] for contract in contracts]
    if len(contract_ids) != len(set(contract_ids)):
        errors.append("duplicate contract ID")
    by_id = {contract["id"]: contract for contract in contracts}
    for contract in contracts:
        owner = contract["owner"]
        if owner not in listed["authoritative_layers"]:
            errors.append(f"contract owner is not authoritative: {contract['id']}")
        headings = HEADING.findall(read_file(owner))
        if headings.count(contract["heading"]) != 1:
            errors.append(f"missing or ambiguous owner heading: {contract['id']}")
        for dependency in contract.get("depends_on", []):
            if dependency not in by_id or dependency == contract["id"]:
                errors.append(f"invalid dependency: {contract['id']} -> {dependency}")

    def visit(identifier: str, active: set[str], done: set[str]) -> None:
        if identifier in active:
            errors.append(f"contract dependency cycle at {identifier}")
            return
        if identifier in done:
            return
        active.add(identifier)
        for dependency in by_id[identifier].get("depends_on", []):
            if dependency in by_id:
                visit(dependency, active, done)
        active.remove(identifier)
        done.add(identifier)

    done: set[str] = set()
    for identifier in by_id:
        visit(identifier, set(), done)

    issues = list(ISSUE.finditer(read_file("docs/v3_backlog.md")))
    issue_ids = [match.group(1) for match in issues]
    if len(issue_ids) != len(set(issue_ids)):
        errors.append("duplicate CA4 issue heading in backlog")
    by_issue = {match.group(1): match.group("body") for match in issues}
    statuses: dict[str, str] = {}
    for match in issues:
        status = STATUS.search(match.group("body"))
        if not status:
            errors.append(f"CA4 issue has no status: {match.group(1)}")
        elif status.group(1) not in {"TODO", "DONE", "NOT_APPLICABLE"}:
            errors.append(f"unknown CA4 status: {match.group(1)} = {status.group(1)}")
        else:
            statuses[match.group(1)] = status.group(1)
    for slice_ in data.get("reviewed_slices", []):
        issue = slice_["issue"]
        if slice_["backlog"] != "docs/v3_backlog.md":
            errors.append(f"unexpected backlog source: {issue}")
        body = by_issue.get(issue, "")
        if not body:
            errors.append(f"reviewed issue absent from backlog: {issue}")
        elif slice_["status"] == "specification_reviewed" and not re.search(
            r"\*\*Status:\*\*\s*DONE\b", body
        ):
            errors.append(f"reviewed issue is not DONE in backlog: {issue}")
        review = read_file(slice_["review"])
        check_local_links(slice_["review"])
        if issue not in review:
            errors.append(f"review issue ID mismatch: {issue}")
        if slice_["evidence"] != "textual_contract_and_scenario_review":
            errors.append(f"unknown evidence type: {issue}")
        if f"**Evidence type:** `{slice_['evidence']}`" not in review:
            errors.append(f"review evidence mismatch: {issue}")
        if not slice_.get("runtime_test"):
            errors.append(f"missing runtime-test status: {issue}")
        elif f"**Runtime test:** `{slice_['runtime_test']}`" not in review:
            errors.append(f"review runtime-test status mismatch: {issue}")
        for identifier in slice_["contracts"]:
            if identifier not in by_id:
                errors.append(f"unknown contract in {issue}: {identifier}")
        for identifier in slice_["design_constraints"]:
            if identifier not in constraint_ids:
                errors.append(f"unknown design constraint in {issue}: {identifier}")
        for term in slice_.get("forbidden_terms", []):
            for owner in listed["authoritative_layers"]:
                if term in read_file(owner):
                    errors.append(f"retired term in authoritative V3 contract: {term} in {owner}")
        for path in slice_["orientation"]:
            if path not in listed["orientation_only"]:
                errors.append(f"unknown orientation reference in {issue}: {path}")

    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(
        f"V3 spec map valid: {len(listed['authoritative_layers'])} layers, "
        f"{len(by_id)} mapped contracts, {len(by_issue)} CA4 issues "
        f"({sum(value == 'TODO' for value in statuses.values())} open), "
        f"{len(data.get('reviewed_slices', []))} reviewed slice(s)."
    )
    print("Structural check only; semantic scenarios and runtime results require separate review.")
    if args.open:
        print(
            "Open CA4 issues: "
            + ", ".join(
                sorted(
                    (key for key, value in statuses.items() if value == "TODO"),
                    key=lambda key: int(key.split("-")[1]),
                )
            )
        )
    if args.issue:
        slice_ = next(
            (item for item in data.get("reviewed_slices", []) if item["issue"] == args.issue),
            None,
        )
        if slice_ is None:
            print(f"ERROR: no contract map for {args.issue}")
            return 1
        closure: set[str] = set()

        def include(identifier: str) -> None:
            if identifier in closure:
                return
            closure.add(identifier)
            for dependency in by_id[identifier].get("depends_on", []):
                include(dependency)

        for identifier in slice_["contracts"]:
            include(identifier)
        print(f"{args.issue} contract closure:")
        for identifier in sorted(closure):
            item = by_id[identifier]
            print(f"  {identifier}: {item['owner']} — {item['heading']}")
        print(f"  decision/history: {slice_['backlog']}")
        print(f"  review: {slice_['review']}")
    return 0


SCENARIO_ID = re.compile(r"^S\d+$")
CITATION = re.compile(r"^(CA4-\d+)/(S\d+)$")


def scenario_ids(review: Path) -> tuple[set[str], set[str]] | None:
    """Return (active, withdrawn) ids of the review's `ID` table, or None without that column.

    A row is withdrawn when its last cell is exactly `withdrawn`.
    """
    if not review.is_file():
        return None
    rows = [
        line.strip().strip("|").split("|")
        for line in review.read_text(encoding="utf-8").splitlines()
        if line.startswith("|")
    ]
    if not rows or rows[0][0].strip() != "ID":
        return None
    active: set[str] = set()
    withdrawn: set[str] = set()
    for cells in rows[2:]:
        identifier = cells[0].strip()
        if SCENARIO_ID.match(identifier):
            (withdrawn if cells[-1].strip().strip("`").lower() == "withdrawn" else active).add(
                identifier
            )
    return active, withdrawn


def spec_citations(tests: Path) -> list[tuple[str, str]]:
    """Collect `(citation, location)` from every `pytest.mark.spec(...)` string argument."""
    found: list[tuple[str, str]] = []
    for path in sorted(tests.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "spec"
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "mark"
            ):
                for argument in node.args:
                    text = argument.value if isinstance(argument, ast.Constant) else None
                    found.append(
                        (text if isinstance(text, str) else repr(text), f"{path}:{node.lineno}")
                    )
    return found


def coverage(issues: list[str], spec_root: Path, tests: Path) -> int:
    """Report uncovered scenarios of `issues` and every marker naming an unknown id."""
    reviews = spec_root / "docs/specs/v3/reviews"
    cited: dict[str, set[str]] = {}
    failed = False
    for citation, location in spec_citations(tests):
        match = CITATION.match(citation)
        ids = scenario_ids(reviews / f"{match.group(1)}.md") if match else None
        if match is None or ids is None or match.group(2) not in ids[0] | ids[1]:
            print(f"ERROR: unknown scenario {citation} at {location}")
            failed = True
            continue
        cited.setdefault(match.group(1), set()).add(match.group(2))
    for issue in issues:
        ids = scenario_ids(reviews / f"{issue}.md")
        if ids is None:
            print(f"ERROR: {issue} has no review with an ID scenario column")
            failed = True
            continue
        missing = sorted(ids[0] - cited.get(issue, set()), key=lambda item: int(item[1:]))
        print(f"{issue}: {len(ids[0])} scenarios, uncovered: {', '.join(missing) or 'none'}")
        failed = failed or bool(missing)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
