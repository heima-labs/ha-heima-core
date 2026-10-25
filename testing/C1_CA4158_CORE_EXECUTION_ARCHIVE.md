# CA4-158 core producer execution archive

Planning `ed46e7a` was read only. Layer 2 §2.5/§2.8.1/§2.9 and Layer 0
§4.7 own this slice. The canonical Layer-2 definition now includes a
`resolved_execution.core_producers` map from stable core producer ids to
their staged SHA-256 semantic fingerprints. The strict archive reader requires
that fifth map, checks digest shape and nonempty ids, and passes the canonical
section to the existing byte-for-byte restage comparison. Duplicate staged
core ids reject before definition hashing. No runtime producer signature is
fabricated from archived data.

The prior four-key archive envelope now rejects with an explicit
`core_producers required` error even if its stored SHA-256 matches its bytes.
There is no deployed V3 archive compatibility commitment in this development
worktree. Layer 0 §4.7's broader bootstrap code-upgrade classification and
automatic invalidation remain an incomplete separate path; this slice does
not claim that an older committed manifest can be activated.

Regression first: an archive test failed with `KeyError: 'core_producers'`
before the projection change. Decision table: valid core map reads and
restages; missing map, wrong execution envelope, non-map core field, malformed
digest and empty id reject; a valid-shaped but drifted core digest fails
restage. Boundaries: two always-declared household producers plus optional
untracked presence (three in this fixture), empty id, 1-character versus
64-character digest, and duplicate staged id. MC/DC: the existing execution
envelope type/key check is exercised with a valid dict, a dict missing the
fifth key, and a non-dict envelope; new projection checks are atomic. A seeded
Hypothesis property varies a presentation-only room name and verifies stable
core signatures while the full definition changes. Three temporary source
mutants were killed and restored: omit the core map, accept duplicate core id,
and accept empty archived core id.

Focused archive and restage tests: 27 passed. Ruff lint, focused format, mypy
for changed sources and diff check passed. Parent integration owns the full
V3 suite; no live HA test, planning edit, push or merge.
