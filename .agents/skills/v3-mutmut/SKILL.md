---
name: v3-mutmut
description: Run and triage a mutmut mutation check on the lines a Heima V3 slice changed, using the R1c/R1d recipe. Use only where rule C-08 in docs/v3/DEVELOPMENT_POLICY.md applies (never on typed staging errors).
---

# V3 mutmut

Scope: rule C-08 in `docs/v3/DEVELOPMENT_POLICY.md`. Not on typed staging errors; only on the
lines the slice changed; one run; unreachable survivors mean the code is removed, not tested
artificially.

## Recipe (from R1c/R1d)

1. Delete `mutants/mutmut-stats.json`, and copy every test file you changed or added into
   `mutants/tests/...` (mutmut does not refresh an existing copy; or remove `mutants/`).
2. Select by name glob: a function `custom_components.heima.v3.runtime.<module>.x_<name>*`,
   a method `...<module>.xǁ<Class>ǁ<method>*`, a whole module `...<module>.*`.
3. Run in the background with the output redirected to a file; never print the progress
   output (its counters include cached results of the whole project).
4. Triage with `.venv-v3/bin/python scripts/v3_mutmut_triage.py <module-or-function>`: true
   status counts, message-only survivors counted, every other survivor printed.
5. Usual equivalents: `cast(None, …)` and `cast` type arguments (runtime no-op), a label
   used only in the message, `None` for a falsy default. Explain each in the commit message.
6. To check one mutant by hand: `cd mutants && MUTANT_UNDER_TEST=<full mutant name>
   ../.venv-v3/bin/python -m pytest -c pytest-v3.ini -p no:randomly <test file>`;
   `mutmut show` also needs the full mutant name.

## Anti-Patterns

- Running mutmut on typed staging errors (C-08 replaces it with full-quadruple table checks
  and fuzz guards).
- Adding an artificial test to kill an unreachable survivor instead of removing the code.
- Reading the mutmut progress counters as the slice result.
