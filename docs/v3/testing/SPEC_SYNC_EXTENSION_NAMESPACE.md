# V3 spec sync: extension source and namespace — 2026-10-20

Scope: CA4-127 and the implemented Layer-0 part of CA4-129. The source
vocabulary replaces `third_party_plugin` with fact-only `extension`. Producer
composition reserves `ext.*` and constrains an extension owner
`layer7.extension.<id>` to three-segment claims in `ext.<id>.*`. The existing
claim-overlap algorithm and duplicate static `(fact_type, Location)` rule remain
the single composition mechanism. Layer 7 execution and its own registry are
not implemented here. `ConfigurationLayer` remains `layer2` through `layer6`.

## Five-method evidence

- **Decision table:** the source-kind tests check the exact fact vocabulary,
  reject the retired kind, and reject `extension` as an action source. The producer
  table crosses ordinary/extension owner with own/other/core namespace and
  accepted/rejected result. It includes an ordinary owner claiming `ext.*`,
  an extension claiming `ext.a.*`, an `a` owner claiming `ext.b.*`, and an
  extension claiming the reserved `manual_hold.lifecycle` core type.
- **Boundary values:** one-segment `ext` and `extent.a.*` are outside the reserved namespace;
  `e*t.a.*` and `*.a.*` overlap it. `ext.a.*` and `ext.a.fact` are valid for
  owner `a`; two- and four-segment variants, uppercase and dotted extension
  IDs, and a wildcard in the extension-ID segment are rejected. Two instances
  claiming the same exact state key at one location are rejected by the
  existing static-state uniqueness check.
- **MC/DC:** for the non-extension compound decision, `extent.a.*` makes
  `len(parts) >= 2` true and overlap false, while `ext.a.*` makes both true
  and changes the outcome. A one-segment claim makes the length guard false;
  overlap is inapplicable because no namespace segment exists. For the
  extension compound decision, three-segment `ext.a.*` passes both length and
  prefix checks; `ext.a` changes only length and fails; `ext.b.*` changes only
  prefix and fails. A valid owner ID and invalid uppercase/dotted IDs exercise
  the owner-grammar gate independently of claim shape.
- **Property-based:** Hypothesis generates two valid extension IDs, accepts a
  fact in the owner's namespace, and rejects another ID's namespace whenever
  the IDs differ.
- **Mutation:** `mutation_fact_sources.py` restores the retired source kind;
  the exact vocabulary test kills it. `mutation_producer_staging.py` removes
  the namespace gate, allows a foreign extension prefix, or ignores overlap
  for an ordinary owner; the decision table kills all three. Both scripts
  also rerun and pass their existing mutation sets from a green baseline.

The source-kind change has no execution-cost effect. Namespace validation
runs once per declared claim during candidate composition; it performs no
I/O, extension call, lock or dynamic import and adds no per-fact lookup. The
existing pairwise claim-conflict check still dominates composition's
worst-case growth. These checks support the Layer-0 staging and Layer-2
hot-path requirements; they are not a runtime latency benchmark or a live HA
performance measurement.

Verification: `.venv-v3/bin/python -m pytest -c pytest-v3.ini -q tests/v3
--hypothesis-seed=3145` passed 2,816 tests after formatting. Both targeted
mutation scripts passed (21 source mutants and 26 producer-staging mutants).
Mypy passed on 79 source files; Ruff lint and format passed on all six changed
Python files; `git diff --check` passed. `python3 scripts/check_v3_specs.py`
reported 9 layers, 165 mapped contracts, 132 CA4 issues and 0 open. The copied
specification paths remain identical to `feat/v3-planning`.
