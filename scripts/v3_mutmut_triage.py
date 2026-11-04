"""Triage mutmut survivors of the given modules: message-only versus the rest.

Usage: `.venv-v3/bin/python scripts/v3_mutmut_triage.py <module-substring> [...]`
Prints the status counts, the number of message-only survivors (a string literal containing a
space replaced by another string or None: log-only after CA4-180) and every other survivor as
`name | old => new`, for manual review. Multi-line statements can be misread; check by hand.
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


def main(modules: list[str]) -> None:
    listing = subprocess.run(
        [MUTMUT, "results", "--all", "true"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    rows = [line.strip() for line in listing if any(module in line for module in modules)]
    print(dict(Counter(row.rsplit(": ", 1)[-1] for row in rows)))
    message_only = 0
    for row in rows:
        name, status = row.rsplit(": ", 1)
        if status != "survived":
            continue
        diff = subprocess.run(
            [MUTMUT, "show", name], capture_output=True, text=True, check=False
        ).stdout.splitlines()
        old = " ".join(line[2:].strip() for line in diff if line.startswith("- "))
        new = " ".join(line[2:].strip() for line in diff if line.startswith("+ "))
        if _message_only(old, new):
            message_only += 1
        else:
            print(f"{name.rsplit('.', 1)[-1]} | {old[:110]} => {new[:110]}")
    print("message-only", message_only)


if __name__ == "__main__":
    main(sys.argv[1:])
