"""Triage mutmut survivors of the given modules: message-only versus the rest.

Usage: `.venv-v3/bin/python scripts/v3_mutmut_triage.py [--base REV] <module-substring> [...]`
Prints the status counts, the number of message-only survivors (a string literal containing a
space replaced by another string or None: log-only after CA4-180) and every other survivor as
`name | old => new`, for manual review. Multi-line statements can be misread; check by hand.
C-08: only survivors on lines the slice changed are printed. A survivor whose mutated line is
not an added line of `git diff REV` (default HEAD; use the slice base for committed work) is
only counted as `unchanged-line`; do not triage it.
"""

import io
import subprocess
import sys
import tokenize
from collections import Counter

MUTMUT = ".venv-v3/bin/mutmut"


def _tokens(source: str) -> list[tuple[int, str]] | None:
    skip = {tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER, tokenize.INDENT, tokenize.DEDENT}
    try:
        return [
            (token.type, token.string)
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type not in skip and token.type != tokenize.COMMENT
        ]
    except tokenize.TokenError, IndentationError:
        return None


def _message_only(old: str, new: str) -> bool:
    before, after = _tokens(old), _tokens(new)
    if not before or not after or len(before) != len(after):
        return False
    changed = [(a, b) for a, b in zip(before, after, strict=True) if a != b]
    return bool(changed) and all(
        a[0] == tokenize.STRING
        and " " in a[1]
        and (b[0] == tokenize.STRING or b == (tokenize.NAME, "None"))
        for a, b in changed
    )


def _source_path(name: str) -> str:
    parts = name.split(".")
    for index, part in enumerate(parts):
        if part.startswith(("x_", "xǁ")):
            return "/".join(parts[:index]) + ".py"
    return "/".join(parts[:-1]) + ".py"


def _changed_lines(base: str, path: str, cache: dict[str, set[str]]) -> set[str]:
    if path not in cache:
        diff = subprocess.run(
            ["git", "diff", "-U0", base, "--", path], capture_output=True, text=True, check=True
        ).stdout.splitlines()
        cache[path] = {
            line[1:].strip()
            for line in diff
            if line.startswith("+") and not line.startswith("+++") and line[1:].strip()
        }
    return cache[path]


def main(base: str, modules: list[str]) -> None:
    listing = subprocess.run(
        [MUTMUT, "results", "--all", "true"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    rows = [line.strip() for line in listing if any(module in line for module in modules)]
    print(dict(Counter(row.rsplit(": ", 1)[-1] for row in rows)))
    message_only = 0
    unchanged_line = 0
    changed: dict[str, set[str]] = {}
    for row in rows:
        name, status = row.rsplit(": ", 1)
        if status != "survived":
            continue
        diff = subprocess.run(
            [MUTMUT, "show", name], capture_output=True, text=True, check=False
        ).stdout.splitlines()
        removed = [
            line[1:].strip() for line in diff if line.startswith("-") and not line.startswith("---")
        ]
        added_in_slice = _changed_lines(base, _source_path(name), changed)
        if removed and not any(line in added_in_slice for line in removed):
            unchanged_line += 1
            continue
        old = " ".join(line[2:].strip() for line in diff if line.startswith("- "))
        new = " ".join(line[2:].strip() for line in diff if line.startswith("+ "))
        if _message_only(old, new):
            message_only += 1
        else:
            print(f"{name.rsplit('.', 1)[-1]} | {old[:110]} => {new[:110]}")
    print("message-only", message_only)
    print("unchanged-line (not triaged)", unchanged_line)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    base = "HEAD"
    if arguments[:1] == ["--base"]:
        base, arguments = arguments[1], arguments[2:]
    main(base, arguments)
