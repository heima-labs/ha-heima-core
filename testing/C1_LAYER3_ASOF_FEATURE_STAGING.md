# C1 Layer-3 state as-of feature staging prerequisite

Planning `aa8ed5b` was read only. Layer 3 §4.2 owns `SampleBinding` and
`AsOfStateFeature`; Layer 0 §4.3–4.4 owns retention and observation coverage.
This bounded common-staging prerequisite accepts an immutable tuple of named
state as-of feature declarations. It resolves each exact state claim through
the existing `FactSlot` resolver, rejects duplicate or empty names, enforces
required/optional missing-representation rules against an explicitly supplied
registered-id set, and preserves declared order. It does not admit a complete
`SampleBinding`: anchor/outcome, window and buffer requirements, historical
reconstruction, coverage, family validation and representation values remain
with subsequent slices.

Regression first: the focused test failed at import because the staging module
did not exist. Decision table: required feature with no missing representation
and optional feature with a registered one stage; required with a representation,
optional without one, optional with an unregistered one, event source and
non-exact state source reject. Boundaries: zero, one and two features; empty and
duplicate feature names; empty/invalid registry ids; wrong primitive types.
MC/DC: no compound Boolean decision remains in changed production code; each
requiredness and membership gate is varied independently by focused tests.
A seeded Hypothesis property generates unique feature names and checks that
staging preserves count and order. Three temporary source mutants were killed
and restored: disable duplicate-name rejection, invert requiredness, and
accept unregistered optional representations.

Focused: 14 passed after a direct-construction regression was added. The
result record now rejects construction outside the staging function; the new
test failed before the correction and killed a temporary guard-removal mutant.
The earlier three selected mutants remained killed. Combined V3 suite: 3,922
passed with Hypothesis seed 3145, excluding the concurrently developed
CA4-158 test module. Ruff lint/focused format, mypy 200 sources and diff check
passed. No live HA test, planning edit, push or merge.
