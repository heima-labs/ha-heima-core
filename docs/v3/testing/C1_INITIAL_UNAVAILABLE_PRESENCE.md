# C1 initial unavailable household presence — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.8.1 and acceptance. A candidate
with zero tracked residents now carries an explicit fixed state claim.
`build_initial_unavailable_presence` requires a bound, active-generation
`system` producer for that claim, builds `available=False` with null value
and confidence, and returns the internal `no_tracked_resident` diagnostic.
The lifecycle owner still needs to call it once after activation, admit the
fact, and publish the diagnostic; this block prepares and verifies that
boundary without claiming an active generation.

## Five-method evidence

- **Decision table:** no tracked residents plus matching active producer builds
  one unavailable fact; an inactive producer rejects; a tracked resident
  rejects; wrong source kind or id rejects.
- **Boundary values:** zero versus one tracked resident; exact matching source
  id versus another id; active versus inactive generation pointer.
- **MC/DC:** source kind and id were independently changed while the other
  condition stayed valid; both invalid cases reject. The zero-tracked plan
  and active-generation checks have independent failing cases.
- **Property-based:** the existing Person producer property varies tracked
  resident count 1–20 and asserts the full availability floor; zero is the
  separate activation boundary. Hypothesis seed 3145.
- **Mutation testing:** temporary `or`→`and` in the source guard and
  `available=False`→`True` in the fact build, with bytecode disabled and
  purged before/after probes. Both killed by the focused tests (one failure
  each).

Focused Person tests: 30 passed. Full V3 suite: 3,586 passed, seed 3145,
two benign pytest rewrite warnings. Ruff lint and format check passed for
the changed files, mypy passed for 169 source files, and diff check passed.
