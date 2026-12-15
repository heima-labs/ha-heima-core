---
name: v3-slice-gates
description: Run the Heima V3 slice gates (full V3 suite, Ruff format and check, mypy, code economy, diff check, CA4 spec coverage) with one command and compact output. Use before every V3 commit and whenever a slice is declared complete.
---

# V3 slice gates

Run from the implementation worktree root:

```bash
bash scripts/v3_gates.sh CA4-<n> [CA4-<m> ...]
```

- Pass the CA4 ids of the slice to enable the spec coverage check (CA4-185). With no ids, the
  coverage check does not run.
- Phases S1 and S2: coverage is informational. An uncovered scenario prints `INFO`.
- From phase S3 on: add `--coverage-gate` as the first argument. An uncovered scenario then
  fails the run.
- Each uncovered scenario needs a one-line reason in the commit message, in every phase.
- `compound-decisions` is INFO: it lists compound decisions on uncommitted changed lines. Apply
  C-09 (`docs/v3/DEVELOPMENT_POLICY.md`) to each one. Run it with `--base <slice base>` for
  committed work.

Output: one `PASS`/`FAIL`/`INFO` line per gate, plus the last 40 lines of each gate that did not
pass. Exit status is non-zero if a blocking gate fails. The fast gates (Ruff, mypy, economy, diff
check) run first; while one fails, pytest prints `SKIP` and does not run, so fix them and rerun.
A full run takes about 90 seconds, almost all of it pytest.

## Panel flows (developer decision 2026-12-10)

If the slice changes a panel flow covered by a scenario of `docs/v3/testing/PANEL_E2E.md` (E1-E6),
also run `npm run e2e` before the commit and write its result in the commit message.

## On failure

- pytest: rerun only the failing ids with `--tb=short`:
  `.venv-v3/bin/python -m pytest -c pytest-v3.ini --tb=short <test ids>`.
- Ruff format: `.venv-v3/bin/ruff format --config ruff-v3.toml <files>`, then rerun the gates.
- economy: the ratchet grew. Remove the growth, or record the justified ratchet change in the
  commit message and `WORKING_CONTEXT.md`.
- Do not commit with a failing blocking gate. Do not report a gate as passed if it did not run.

## Focused tests

During the slice, run only the focused tests with `-q` and show failures and the summary. Run
the full gates once before each commit.

## Anti-Patterns

- Piping a gate through `tail` without `pipefail`: the exit status of `tail` hides the failure.
  The script uses `pipefail` and per-gate logs for this reason.
- Printing full test, lint or mypy output when it passed.
- Claiming "all gates green" from a focused test run.
