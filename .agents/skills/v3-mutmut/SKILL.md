---
name: v3-mutmut
description: Run and triage a mutmut mutation check on the lines a Heima V3 slice changed, using the R1c/R1d recipe. Use only where rule C-08 in docs/v3/DEVELOPMENT_POLICY.md applies (never on typed staging errors).
---

# V3 mutmut

Scope: rule C-08 in `docs/v3/DEVELOPMENT_POLICY.md`. Not on typed staging errors; only on the
lines the slice changed; one run; unreachable survivors mean the code is removed, not tested
artificially.

## When to run (C-08 amended 2026-12-10)

- Run only on changed functions in persistence-integrity (`storage/`, change-set and successor
  staging, notification outbox), safety or authority logic. Everything else is exempt: scenario
  tests plus C-09 (a) rows for listed compound decisions, and one exemption line.
- Before the run, count the selected mutants (generate, then count the keys of the selected
  functions in `mutants/**/*.meta`). Above about 300, do not run: extract the changed logic into a
  smaller function, or apply C-09 (a) rows.
- If the baseline fails inside `mutants/` with no mutant active after `scripts/v3_mutmut_sync.py`
  ran, record the reason in one line and apply C-09 (a). Do not diagnose the environment inside
  the slice.

## Recipe (from R1c/R1d)

1. Delete `mutants/mutmut-stats.json`, then run
   `.venv-v3/bin/python scripts/v3_mutmut_sync.py`. mutmut regenerates mutated sources but
   never refreshes the tests, resources and `also_copy` paths of an existing `mutants/`; a stale
   copy fails the no-mutant baseline (RC-5-FIX old panel test, ARCH-0 untranslated title). Do
   not remove `mutants/`: the sandbox rejects `rm -rf`.
2. Select by name glob: a function `custom_components.heima.v3.runtime.<module>.x_<name>*`,
   a method `...<module>.xǁ<Class>ǁ<method>*`, a whole module `...<module>.*`.
3. Run in the background with the output redirected to a file; never print the progress
   output (its counters include cached results of the whole project).
4. Triage with `.venv-v3/bin/python scripts/v3_mutmut_triage.py --base <slice base>
   <module-or-function>`. Use `HEAD` for uncommitted work, or the commit before the slice. The
   script prints true status counts, counts message-only survivors and survivors on lines the
   slice did not change, and prints every other survivor. Triage only the printed survivors.
   Do not inspect `unchanged-line` survivors, and do not write tests for them.
   MC/DC (C-09): for compound decisions listed by `scripts/v3_compound_decisions.py`, safety,
   authority and persistence-integrity logic needs parametrized MC/DC rows and a
   `MC/DC: <test id>` line. For other logic, the mutmut line is the evidence when no
   non-equivalent survivor remains on the decision.
5. After you strengthen tests for the printed survivors, run `scripts/v3_mutmut_sync.py` again
   and rerun once, only the survivor mutants by full name
   (`mutmut run <name> <name> ...`), never the function glob. Report that result. Do not
   iterate further: a survivor still alive after that rerun gets an equivalence or contract-gap
   explanation in the commit message.
6. Usual equivalents: `cast(None, …)` and `cast` type arguments (runtime no-op), a label
   used only in the message, `None` for a falsy default. Explain each in the commit message.
7. To check one mutant by hand: `cd mutants && MUTANT_UNDER_TEST=<full mutant name>
   ../.venv-v3/bin/python -m pytest -c pytest-v3.ini -p no:randomly <test file>`;
   `mutmut show` also needs the full mutant name.

## Anti-Patterns

- Running mutmut on typed staging errors (C-08 replaces it with full-quadruple table checks
  and fuzz guards).
- Adding an artificial test to kill an unreachable survivor instead of removing the code.
- Reading the mutmut progress counters as the slice result.
- Rerunning the whole function glob after each test fix (2026-12-21, RC-1a: 3 runs on the
  migration, 4 on the system commit). The full V3 suite in `v3-slice-gates` already covers
  regressions in callers; mutmut measures only whether the tests detect faults in the changed
  lines.
- Running the triage without `--base`, or reviewing survivors on lines the slice did not change.
